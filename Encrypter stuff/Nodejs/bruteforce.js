const fs = require("fs");
const os = require("os");
const { Worker, isMainThread, parentPort, workerData } = require("worker_threads");
const crypto = require("crypto");

// -----------------------------
// Character sets
// -----------------------------
const fullAlphabet =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZ" +
  "abcdefghijklmnopqrstuvwxyz" +
  "0123456789" +
  "~`!@#$%^&*()=_+[]{}\\|;:'\"<>/?";

const alphaNumericAlphabet =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZ" +
  "abcdefghijklmnopqrstuvwxyz" +
  "0123456789";

const digitsAlphabet = "0123456789";

// -----------------------------
// Key derivation (same as browser)
// -----------------------------
function deriveKey(pin) {
  let raw = Buffer.from(pin, "utf8");
  while (raw.length < 32) {
    raw = Buffer.concat([raw, Buffer.from(pin, "utf8")]);
  }
  raw = raw.slice(0, 32);
  return raw;
}

// -----------------------------
// AES-GCM test decrypt
// -----------------------------
function tryDecrypt(iv, encrypted, key) {
  try {
    const decipher = crypto.createDecipheriv("aes-256-gcm", key, iv);
    decipher.setAuthTag(encrypted.slice(encrypted.length - 16));
    const data = encrypted.slice(0, encrypted.length - 16);
    decipher.update(data);
    decipher.final();
    return true;
  } catch {
    return false;
  }
}

// -----------------------------
// Parse .encpack file
// -----------------------------
function parseEncpack(buffer) {
  const bytes = new Uint8Array(buffer);
  let offset = 0;

  function readLine() {
    let s = "";
    while (offset < bytes.length && bytes[offset] !== 10) {
      s += String.fromCharCode(bytes[offset]);
      offset++;
    }
    offset++;
    return s;
  }

  function peekLine() {
    let i = offset;
    let s = "";
    while (i < bytes.length && bytes[i] !== 10) {
      s += String.fromCharCode(bytes[i]);
      i++;
    }
    return s;
  }

  let folderName = null;
  const files = [];

  while (offset < bytes.length) {
    const line = readLine();

    if (line.startsWith("FOLDER:")) {
      folderName = line.substring(7).trim();
      continue;
    }

    if (line.startsWith("FILE:")) {
      const path = line.substring(5).trim();
      const chunks = [];

      while (true) {
        const peek = peekLine();
        if (peek === "END_FILE") {
          readLine();
          break;
        }

        const iv = bytes.slice(offset, offset + 12);
        offset += 12;

        const lenBytes = bytes.slice(offset, offset + 4);
        offset += 4;
        const length = new DataView(lenBytes.buffer).getUint32(0, true);

        const encrypted = bytes.slice(offset, offset + length);
        offset += length;

        chunks.push({ iv, encrypted });
      }

      files.push({ path, chunks });
    }
  }

  return { folderName, files };
}

// -----------------------------
// Worker thread brute force (BigInt range-based, longest-first)
// -----------------------------
if (!isMainThread) {
  const { alphabet, maxLength, startIndexStr, endIndexStr, firstChunk } = workerData;

  const base = alphabet.length;
  const startIndex = BigInt(startIndexStr);
  const endIndex = BigInt(endIndexStr);

  function indexToCombo(index) {
    let idx = index;
    for (let length = maxLength; length >= 1; length--) {
      const count = BigInt(base) ** BigInt(length);
      if (idx < count) {
        // convert idx to base-N with padding to `length`
        let n = idx;
        const chars = new Array(length);
        for (let pos = length - 1; pos >= 0; pos--) {
          const digit = Number(n % BigInt(base));
          chars[pos] = alphabet[digit];
          n = n / BigInt(base);
        }
        return chars.join("");
      }
      idx -= count;
    }
    throw new Error("index out of range");
  }

  let attempts = 0n;
  const reportEvery = 50000n;

  for (let i = startIndex; i < endIndex; i++) {
    const combo = indexToCombo(i);
    attempts++;

    const key = deriveKey(combo);
    if (tryDecrypt(firstChunk.iv, firstChunk.encrypted, key)) {
      parentPort.postMessage({ found: combo, attempts: attempts.toString() });
      process.exit(0);
    }

    if (attempts % reportEvery === 0n) {
      parentPort.postMessage({ progress: attempts.toString(), last: combo });
    }
  }

  parentPort.postMessage({ done: attempts.toString() });
  process.exit(0);
}

// -----------------------------
// Main thread
// -----------------------------
async function main() {
  const filePath = process.argv[2];
  const charset = process.argv[3] || "digits";
  const maxLength = parseInt(process.argv[4] || "6");
  const startCombo = process.argv[5] || "";
  const workerCount = parseInt(process.argv[6] || String(os.cpus().length));

  if (!filePath) {
    console.log("Usage: node bruteforce.js <file.encpack> <charset> <maxLength> <startCombo> <workers>");
    process.exit(1);
  }

  const buffer = fs.readFileSync(filePath);
  const parsed = parseEncpack(buffer);

  const firstChunk = parsed.files[0].chunks[0];

  let alphabet;
  if (charset === "digits") alphabet = digitsAlphabet;
  else if (charset === "alphanumeric") alphabet = alphaNumericAlphabet;
  else alphabet = fullAlphabet;

  console.log("Starting brute force...");
  console.log("Alphabet size:", alphabet.length);
  // compute total number of combinations (BigInt)
  const base = BigInt(alphabet.length);
  function powBig(n, e) {
    let r = 1n;
    for (let i = 0; i < e; i++) r *= n;
    return r;
  }

  let totalCombos = 0n;
  for (let len = 1; len <= maxLength; len++) {
    totalCombos += powBig(base, len);
  }

  // helper to convert a starting combo string to a global index (longest-first ordering)
  function comboToIndex(combo) {
    if (!combo) return 0n;
    const len = combo.length;
    let idx = 0n;
    for (let l = maxLength; l > len; l--) {
      idx += powBig(base, l);
    }
    // value within length `len`
    let val = 0n;
    for (let i = 0; i < combo.length; i++) {
      const d = BigInt(alphabet.indexOf(combo[i]));
      if (d < 0) throw new Error("Invalid character in startCombo");
      val = val * base + d;
    }
    idx += val;
    return idx;
  }

  const startIndexGlobal = startCombo ? comboToIndex(startCombo) : 0n;

  let active = workerCount;
  let totalAttempts = 0n;

  for (let i = 0; i < workerCount; i++) {
    const chunk = totalCombos / BigInt(workerCount);
    const start = chunk * BigInt(i);
    const end = (i === workerCount - 1) ? totalCombos : start + chunk;

    // ensure we respect startCombo
    const workerStart = start < startIndexGlobal ? startIndexGlobal : start;

    const worker = new Worker(__filename, {
      workerData: {
        alphabet,
        maxLength,
        startIndexStr: workerStart.toString(),
        endIndexStr: end.toString(),
        firstChunk
      }
    });

    worker.on("message", msg => {
      if (msg.found) {
        console.log("FOUND PIN:", msg.found);
        process.exit(0);
      }
      if (msg.progress) {
        console.log(`Worker ${i}: ${msg.progress} attempts, last=${msg.last}`);
      }
      if (msg.done) {
        totalAttempts += BigInt(msg.done);
        active--;
        if (active === 0) {
          console.log("Finished. No PIN found.");
          console.log("Total attempts:", totalAttempts.toString());
          process.exit(0);
        }
      }
    });
  }
}

main();

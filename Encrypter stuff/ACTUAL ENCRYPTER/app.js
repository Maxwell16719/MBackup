/* ============================================================
   Neon Encryptor — Full Clean Rewrite (Final Version)
   ============================================================ */

/* ------------------------------
   Logging helper
------------------------------ */
function log(msg) {
  const box = document.getElementById("log");
  box.textContent += msg + "\n";
  box.scrollTop = box.scrollHeight;
}

/* ------------------------------
   iPad detection
------------------------------ */
const isiPad =
  /iPad|Macintosh/.test(navigator.userAgent) &&
  "ontouchend" in document;

if (isiPad) {
  document.getElementById("folderInput").style.display = "none";
  document.getElementById("folderInputiPad").style.display = "block";
  document.getElementById("folderLabel").textContent =
    "Select Multiple Files (iPad)";
}

/* ------------------------------
   Key derivation from PIN
------------------------------ */
async function deriveKey(pin) {
  const enc = new TextEncoder();
  let raw = enc.encode(pin);

  while (raw.length < 32) raw = new Uint8Array([...raw, ...enc.encode(pin)]);
  raw = raw.slice(0, 32);

  return crypto.subtle.importKey(
    "raw",
    raw,
    { name: "AES-GCM" },
    false,
    ["encrypt", "decrypt"]
  );
}

/* ------------------------------
   Save blob to file
------------------------------ */
function save(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/* ------------------------------
   Chunk size
------------------------------ */
const CHUNK = 256 * 1024;

/* ============================================================
   SINGLE-FILE ENCRYPTION (1 BAR + ETA + SPEED)
   ============================================================ */
async function encryptChunks(file, key, dash) {
  const reader = file.stream().getReader();
  const chunks = [];

  let processed = 0;
  const total = file.size;
  const start = performance.now();

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    let offset = 0;
    while (offset < value.length) {
      const slice = value.slice(offset, offset + CHUNK);
      offset += CHUNK;

      const iv = crypto.getRandomValues(new Uint8Array(12));
      const encrypted = await crypto.subtle.encrypt(
        { name: "AES-GCM", iv },
        key,
        slice
      );

      const len = new Uint8Array(4);
      new DataView(len.buffer).setUint32(0, encrypted.byteLength, true);

      chunks.push({ iv, len, encrypted: new Uint8Array(encrypted) });

      processed += slice.length;

      // UI updates
      const percent = (processed / total) * 100;
      dash.bar.style.width = percent + "%";
      dash.percent.textContent = percent.toFixed(1) + "%";
      dash.mb.textContent = (processed / 1_000_000).toFixed(1);
      dash.total.textContent = (total / 1_000_000).toFixed(1);

      const elapsed = (performance.now() - start) / 1000;
      const speed = processed / elapsed;
      dash.speed.textContent = (speed / 1_000_000).toFixed(1);

      const eta = (total - processed) / speed;
      dash.eta.textContent = eta.toFixed(1) + "s";
    }
  }

  return chunks;
}

/* ------------------------------
   Build unified .encpack entry
------------------------------ */
function buildFileEntry(path, chunks) {
  const enc = new TextEncoder();
  const out = [];

  out.push(enc.encode(`FILE:${path}\n`));

  for (const c of chunks) {
    out.push(c.iv);
    out.push(c.len);
    out.push(c.encrypted);
  }

  out.push(enc.encode("END_FILE\n"));
  return out;
}

/* ------------------------------
   SAFE readLine
------------------------------ */
function readLineSafe(bytes, offsetObj) {
  let offset = offsetObj.value;
  if (offset >= bytes.length) throw new Error("Unexpected EOF");

  let s = "";
  while (offset < bytes.length && bytes[offset] !== 10) {
    s += String.fromCharCode(bytes[offset]);
    offset++;
  }
  offset++; // consume newline

  offsetObj.value = offset;
  return s;
}

/* ------------------------------
   Peek line without consuming
------------------------------ */
function peekLine(bytes, offset) {
  let i = offset;
  let s = "";
  while (i < bytes.length && bytes[i] !== 10) {
    s += String.fromCharCode(bytes[i]);
    i++;
  }
  return s;
}

/* ------------------------------
   Parse .encpack
------------------------------ */
function parseEncpack(buffer) {
  const bytes = new Uint8Array(buffer);
  const offsetObj = { value: 0 };

  let folderName = null;
  const files = [];

  while (offsetObj.value < bytes.length) {
    const line = readLineSafe(bytes, offsetObj);

    if (line.startsWith("FOLDER:")) {
      folderName = line.substring(7).trim();
      continue;
    }

    if (line.startsWith("FILE:")) {
      const path = line.substring(5).trim();
      const chunks = [];

      while (true) {
        const peek = peekLine(bytes, offsetObj.value);
        if (peek === "END_FILE") {
          readLineSafe(bytes, offsetObj);
          break;
        }

        if (offsetObj.value + 12 > bytes.length)
          throw new Error("Corrupted file: Missing IV.");

        const iv = bytes.slice(offsetObj.value, offsetObj.value + 12);
        offsetObj.value += 12;

        if (offsetObj.value + 4 > bytes.length)
          throw new Error("Corrupted file: Missing length header.");

        const lenBytes = bytes.slice(offsetObj.value, offsetObj.value + 4);
        offsetObj.value += 4;

        const length = new DataView(lenBytes.buffer).getUint32(0, true);

        if (offsetObj.value + length > bytes.length)
          throw new Error("Corrupted file: Encrypted chunk length mismatch.");

        const encrypted = bytes.slice(offsetObj.value, offsetObj.value + length);
        offsetObj.value += length;

        chunks.push({ iv, encrypted });
      }

      files.push({ path, chunks });
    }
  }

  return { folderName, files };
}

/* ============================================================
   SINGLE-FILE DECRYPTION (1 BAR + ETA + SPEED)
   ============================================================ */
async function decryptChunks(chunks, key, dash) {
  let processed = 0;
  const total = chunks.reduce((a, c) => a + c.encrypted.length, 0);
  const start = performance.now();

  const output = [];

  for (const c of chunks) {
    let decrypted;

    try {
      decrypted = await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: c.iv },
        key,
        c.encrypted
      );
    } catch (err) {
      if (err.message.includes("OperationError")) {
        alert("❌ Wrong PIN — authentication failed.");
        log("❌ Wrong PIN — AES-GCM authentication failed.");
        throw new Error("AUTH_FAIL");
      }

      log("⚠ Warning: A chunk failed to decrypt. Skipping corrupted chunk.");
      continue;
    }

    output.push(new Uint8Array(decrypted));

    processed += c.encrypted.length;

    const percent = (processed / total) * 100;
    dash.bar.style.width = percent + "%";
    dash.percent.textContent = percent.toFixed(1) + "%";
    dash.mb.textContent = (processed / 1_000_000).toFixed(1);
    dash.total.textContent = (total / 1_000_000).toFixed(1);

    const elapsed = (performance.now() - start) / 1000;
    const speed = processed / elapsed;
    dash.speed.textContent = (speed / 1_000_000).toFixed(1);

    const eta = (total - processed) / speed;
    dash.eta.textContent = eta.toFixed(1) + "s";
  }

  return output;
}

/* ------------------------------
   Folder file list
------------------------------ */
function getFolderFiles() {
  const input = isiPad
    ? document.getElementById("folderInputiPad")
    : document.getElementById("folderInput");

  return [...input.files].map(f => ({
    file: f,
    path: f.webkitRelativePath || f.name
  }));
}

/* ============================================================
   ENCRYPT SINGLE FILE
   ============================================================ */
document.getElementById("encryptBtn").onclick = async () => {
  const file = document.getElementById("fileInput").files[0];
  const pin = document.getElementById("pinInput").value;

  if (!file) return alert("Select a file");
  if (!pin) return alert("Enter PIN");

  const name = prompt("Encrypted file name:", file.name + ".encpack");
  if (!name) return;

  const dash = {
    bar: document.getElementById("encProgress"),
    percent: document.getElementById("encPercent"),
    mb: document.getElementById("encMB"),
    total: document.getElementById("encTotal"),
    speed: document.getElementById("encSpeed"),
    eta: document.getElementById("encETA")
  };

  log("Encrypting file...");

  const key = await deriveKey(pin);
  const chunks = await encryptChunks(file, key, dash);

  const out = buildFileEntry(file.name, chunks);

  save(new Blob(out.flat()), name);
  log("File encrypted.");
};

/* ============================================================
   FOLDER ENCRYPTION — 3 BARS + ETA
   ============================================================ */
document.getElementById("encryptFolderBtn").onclick = async () => {
  const files = getFolderFiles();
  const pin = document.getElementById("pinInput").value;

  if (files.length === 0) return alert("Select folder files");
  if (!pin) return alert("Enter PIN");

  const folderName = prompt("Folder name:");
  if (!folderName) return;

  const name = prompt("Encrypted file name:", folderName + ".encpack");
  if (!name) return;

  log("Encrypting folder...");

  const key = await deriveKey(pin);
  const enc = new TextEncoder();

  // UI elements
  const overallBar = document.getElementById("overallProgress");
  const fileBar = document.getElementById("fileProgress");
  const chunkBar = document.getElementById("chunkProgress");

  const overallPercent = document.getElementById("overallPercent");
  const filePercent = document.getElementById("filePercent");
  const chunkPercent = document.getElementById("chunkPercent");

  const overallMB = document.getElementById("overallMB");
  const overallTotal = document.getElementById("overallTotal");

  const overallETA = document.getElementById("overallETA");
  const fileETA = document.getElementById("fileETA");

  const fileIndex = document.getElementById("fileIndex");
  const fileCount = document.getElementById("fileCount");
  const currentFileName = document.getElementById("currentFileName");

  // Total size for overall progress
  const totalSize = files.reduce((a, f) => a + f.file.size, 0);
  overallTotal.textContent = (totalSize / 1_000_000).toFixed(1);

  let processedTotal = 0;
  fileCount.textContent = files.length;

  const out = [];
  out.push(enc.encode(`FOLDER:${folderName}\n`));

  const overallStart = performance.now();
  let fileStart = 0;

  let fileNumber = 0;

  for (const entry of files) {
    fileNumber++;
    fileIndex.textContent = fileNumber;
    currentFileName.textContent = "Current file: " + entry.path;

    fileBar.style.width = "0%";
    filePercent.textContent = "0%";
    fileETA.textContent = "0s";

    fileStart = performance.now();

    out.push(enc.encode(`FILE:${entry.path}\n`));

    const reader = entry.file.stream().getReader();
    const fileSize = entry.file.size;
    let fileProcessed = 0;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      let offset = 0;
      while (offset < value.length) {
        const slice = value.slice(offset, offset + CHUNK);
        offset += CHUNK;

        // chunk progress
        const chunkProgress = (offset / value.length) * 100;
        chunkBar.style.width = chunkProgress + "%";
        chunkPercent.textContent = chunkProgress.toFixed(1) + "%";

        const iv = crypto.getRandomValues(new Uint8Array(12));
        const encrypted = await crypto.subtle.encrypt(
          { name: "AES-GCM", iv },
          key,
          slice
        );

        const len = new Uint8Array(4);
        new DataView(len.buffer).setUint32(0, encrypted.byteLength, true);

        out.push(iv, len, new Uint8Array(encrypted));

        // update file progress + ETA
        fileProcessed += slice.length;
        const fileProg = (fileProcessed / fileSize) * 100;
        fileBar.style.width = fileProg + "%";
        filePercent.textContent = fileProg.toFixed(1) + "%";

        const fileElapsed = (performance.now() - fileStart) / 1000;
        const fileSpeed = fileProcessed / fileElapsed;
        const fileETAvalue = (fileSize - fileProcessed) / fileSpeed;
        fileETA.textContent = fileETAvalue.toFixed(1) + "s";

        // update overall progress + ETA
        processedTotal += slice.length;
        const overallProg = (processedTotal / totalSize) * 100;
        overallBar.style.width = overallProg + "%";
        overallPercent.textContent = overallProg.toFixed(1) + "%";
        overallMB.textContent = (processedTotal / 1_000_000).toFixed(1);

        const overallElapsed = (performance.now() - overallStart) / 1000;
        const overallSpeed = processedTotal / overallElapsed;
        const overallETAvalue = (totalSize - processedTotal) / overallSpeed;
        overallETA.textContent = overallETAvalue.toFixed(1) + "s";
      }
    }

    out.push(enc.encode("END_FILE\n"));
  }

  out.push(enc.encode("END_FOLDER\n"));

  save(new Blob(out.flat()), name);
  log("Folder encrypted.");
};

/* ============================================================
   DECRYPT — FILE OR FOLDER
   ============================================================ */
document.getElementById("decryptBtn").onclick = async () => {
  const file = document.getElementById("decInput").files[0];
  const pin = document.getElementById("pinInput").value;

  if (!file) return alert("Select .encpack file");
  if (!pin) return alert("Enter PIN");

  log("Decrypting...");

  let buffer;

  try {
    buffer = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsArrayBuffer(file);
    });
  } catch (err) {
    alert("❌ Failed to read file.");
    log("❌ File read error.");
    return;
  }

  let parsed;
  try {
    parsed = parseEncpack(buffer);
  } catch (err) {
    alert("❌ Corrupted .encpack file.\n" + err.message);
    log("❌ " + err.message);
    return;
  }

  const key = await deriveKey(pin);

  /* ------------------------------
     Single file decryption
  ------------------------------ */
  if (!parsed.folderName) {
    const entry = parsed.files[0];

    const dash = {
      bar: document.getElementById("encProgress"),
      percent: document.getElementById("encPercent"),
      mb: document.getElementById("encMB"),
      total: document.getElementById("encTotal"),
      speed: document.getElementById("encSpeed"),
      eta: document.getElementById("encETA")
    };

    const output = await decryptChunks(entry.chunks, key, dash);
    save(new Blob(output), entry.path);
    log("File decrypted.");
    return;
  }

  /* ============================================================
     FOLDER DECRYPTION — 3 BARS + ETA
     ============================================================ */
  const suggested = parsed.folderName + "_decrypted";
  const zipName = prompt("ZIP name:", suggested);
  if (!zipName) return;

  const zip = new JSZip();
  const root = zip.folder(zipName).folder(parsed.folderName);

  // UI elements
  const overallBar = document.getElementById("decOverallProgress");
  const fileBar = document.getElementById("decFileProgress");
  const chunkBar = document.getElementById("decChunkProgress");

  const overallPercent = document.getElementById("decOverallPercent");
  const filePercent = document.getElementById("decFilePercent");
  const chunkPercent = document.getElementById("decChunkPercent");

  const overallMB = document.getElementById("decOverallMB");
  const overallTotal = document.getElementById("decOverallTotal");

  const overallETA = document.getElementById("decOverallETA");
  const fileETA = document.getElementById("decFileETA");

  const fileIndex = document.getElementById("decFileIndex");
  const fileCount = document.getElementById("decFileCount");
  const currentFileName = document.getElementById("decCurrentFileName");

  const totalSize = parsed.files.reduce(
    (a, f) => a + f.chunks.reduce((b, c) => b + c.encrypted.length, 0),
    0
  );

  overallTotal.textContent = (totalSize / 1_000_000).toFixed(1);
  fileCount.textContent = parsed.files.length;

    let processedTotal = 0;
  const overallStart = performance.now();
  let fileStart = 0;

  let fileNumber = 0;

  for (const f of parsed.files) {
    fileNumber++;
    fileIndex.textContent = fileNumber;
    currentFileName.textContent = "Current file: " + f.path;

    // Reset file bar
    fileBar.style.width = "0%";
    filePercent.textContent = "0%";
    fileETA.textContent = "0s";

    fileStart = performance.now();

    const fileSize = f.chunks.reduce((a, c) => a + c.encrypted.length, 0);
    let fileProcessed = 0;

    const outputChunks = [];

    for (const c of f.chunks) {
      // chunk progress
      const chunkProg = (fileProcessed / fileSize) * 100;
      chunkBar.style.width = chunkProg + "%";
      chunkPercent.textContent = chunkProg.toFixed(1) + "%";

      let decrypted;
      try {
        decrypted = await crypto.subtle.decrypt(
          { name: "AES-GCM", iv: c.iv },
          key,
          c.encrypted
        );
      } catch (err) {
        if (err.message.includes("OperationError")) {
          alert("❌ Wrong PIN — authentication failed.");
          log("❌ Wrong PIN — AES-GCM authentication failed.");
          throw new Error("AUTH_FAIL");
        }
        log("⚠ Warning: A chunk failed to decrypt. Skipping corrupted chunk.");
        continue;
      }

      outputChunks.push(new Uint8Array(decrypted));

      // update file progress + ETA
      fileProcessed += c.encrypted.length;
      const fileProg = (fileProcessed / fileSize) * 100;
      fileBar.style.width = fileProg + "%";
      filePercent.textContent = fileProg.toFixed(1) + "%";

      const fileElapsed = (performance.now() - fileStart) / 1000;
      const fileSpeed = fileProcessed / fileElapsed;
      const fileETAvalue = (fileSize - fileProcessed) / fileSpeed;
      fileETA.textContent = fileETAvalue.toFixed(1) + "s";

      // update overall progress + ETA
      processedTotal += c.encrypted.length;
      const overallProg = (processedTotal / totalSize) * 100;
      overallBar.style.width = overallProg + "%";
      overallPercent.textContent = overallProg.toFixed(1) + "%";
      overallMB.textContent = (processedTotal / 1_000_000).toFixed(1);

      const overallElapsed = (performance.now() - overallStart) / 1000;
      const overallSpeed = processedTotal / overallElapsed;
      const overallETAvalue = (totalSize - processedTotal) / overallSpeed;
      overallETA.textContent = overallETAvalue.toFixed(1) + "s";
    }

    // write file to zip
    root.file(f.path, new Blob(outputChunks));
  }

  const blob = await zip.generateAsync({ type: "blob" });
  save(blob, zipName + ".zip");

  log("Folder decrypted.");
};

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from diffusers import StableDiffusionPipeline
import imageio, requests
from bs4 import BeautifulSoup

# ---------- TEXT CHAT (TinyLlama) ----------
text_model = AutoModelForCausalLM.from_pretrained(
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0",
    torch_dtype=torch.float16,
    device_map="cpu"   # force CPU so it won't crash
)
text_tokenizer = AutoTokenizer.from_pretrained("TinyLlama/TinyLlama-1.1B-Chat-v1.0")

def chat_once(prompt, max_new_tokens=200):
    inputs = text_tokenizer(prompt, return_tensors="pt")
    outputs = text_model.generate(
        **inputs,
        max_new_tokens=max_new_tokens,
        temperature=0.7,
        do_sample=True,
        pad_token_id=text_tokenizer.eos_token_id,
    )
    return text_tokenizer.decode(outputs[0], skip_special_tokens=True)

# ---------- IMAGE GENERATION ----------
pipe = StableDiffusionPipeline.from_pretrained("runwayml/stable-diffusion-v1-5")
pipe = pipe.to("cpu")  # CPU mode so it won't crash

def generate_image(prompt, filename="output.png"):
    image = pipe(prompt).images[0]
    image.save(filename)
    return filename

# ---------- VIDEO GENERATION ----------
def generate_video(prompt, frames=4, filename="output.mp4"):
    imgs = []
    for i in range(frames):
        img = pipe(f"{prompt}, frame {i}").images[0]
        frame_file = f"frame_{i}.png"
        img.save(frame_file)
        imgs.append(imageio.imread(frame_file))
    imageio.mimsave(filename, imgs, fps=2)
    return filename

# ---------- CODE GENERATION ----------
code_model = AutoModelForCausalLM.from_pretrained("Salesforce/codegen-350M-mono")
code_tokenizer = AutoTokenizer.from_pretrained("Salesforce/codegen-350M-mono")

def generate_code(prompt):
    inputs = code_tokenizer(prompt, return_tensors="pt")
    outputs = code_model.generate(**inputs, max_length=256)
    return code_tokenizer.decode(outputs[0], skip_special_tokens=True)

def fix_code(broken_code):
    prompt = f"Fix this Python code:\n{broken_code}"
    return generate_code(prompt)

# ---------- WEB SEARCH ----------
def web_search(query, max_results=3):
    url = f"https://www.google.com/search?q={query}"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers)
    soup = BeautifulSoup(r.text, "html.parser")
    results = []
    for g in soup.select("div.g")[:max_results]:
        text = g.get_text(" ", strip=True)
        results.append(text)
    return "\n".join(results)

# ---------- MAIN LOOP ----------
if __name__ == "__main__":
    print("Multi-modal Assistant. Modes: text, image, video, code, fix, search. Type 'exit' to quit.\n")
    while True:
        mode = input("Mode [text/image/video/code/fix/search]: ").strip().lower()
        if mode == "exit":
            break
        prompt = input("Prompt: ")

        if mode == "text":
            print("Assistant:", chat_once(prompt))
        elif mode == "image":
            fn = generate_image(prompt)
            print(f"Image saved to {fn}")
        elif mode == "video":
            fn = generate_video(prompt)
            print(f"Video saved to {fn}")
        elif mode == "code":
            print(generate_code(prompt))
        elif mode == "fix":
            print(fix_code(prompt))
        elif mode == "search":
            results = web_search(prompt)
            print("Search results:\n", results)
            reply = chat_once(f"Summarize these search results:\n{results}")
            print("Assistant summary:", reply)
        else:
            print("Unknown mode.")

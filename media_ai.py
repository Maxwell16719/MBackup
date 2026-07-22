import torch
from diffusers import StableDiffusionPipeline
import imageio
import os

# ---------- DEVICE SELECTION ----------
def get_device():
    if torch.cuda.is_available():
        print("Using GPU (CUDA)")
        return "cuda"
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        print("Using Apple MPS (macOS)")
        return "mps"
    else:
        print("Using CPU (slow)")
        return "cpu"

device = get_device()

# ---------- LOAD STABLE DIFFUSION (FAST MODE) ----------
print("Loading Stable Diffusion (FAST MODE)...")

pipe = StableDiffusionPipeline.from_pretrained(
    "runwayml/stable-diffusion-v1-5",
    torch_dtype=torch.float16 if device != "cpu" else torch.float32,
    safety_checker=None,            # HUGE SPEED BOOST
    variant="fp16"                  # Faster model loading
)

# Memory-efficient attention (if available)
try:
    pipe.enable_xformers_memory_efficient_attention()
    print("Enabled xformers memory-efficient attention.")
except:
    print("xformers not available.")

# Move model to device
pipe = pipe.to(device)

# Additional speed boosts
pipe.unet.to(memory_format=torch.channels_last)
pipe.enable_vae_tiling()

if device == "cuda":
    pipe.enable_model_cpu_offload()  # Best for low VRAM GPUs
elif device == "mps":
    pipe.enable_sequential_cpu_offload()

print("Model loaded FAST.\n")

# ---------- IMAGE GENERATION ----------
def generate_image(prompt, filename="image.png"):
    print(f"Generating image for prompt: {prompt}")

    with torch.autocast(device):
        image = pipe(prompt).images[0]

    image.save(filename)
    print(f"Saved image to {filename}")
    return filename

# ---------- VIDEO GENERATION ----------
def generate_video(prompt, frames=8, filename="video.mp4"):
    print(f"Generating video for prompt: {prompt} ({frames} frames)")
    imgs = []

    for i in range(frames):
        frame_prompt = f"{prompt}, frame {i}"

        with torch.autocast(device):
            img = pipe(frame_prompt).images[0]

        frame_file = f"frame_{i}.png"
        img.save(frame_file)
        imgs.append(imageio.imread(frame_file))
        print(f"Generated frame {i}")

    imageio.mimsave(filename, imgs, fps=2)
    print(f"Saved video to {filename}")

    for i in range(frames):
        os.remove(f"frame_{i}.png")

    return filename

# ---------- MAIN CLI LOOP ----------
if __name__ == "__main__":
    print("Media AI: FAST image + video generator")
    print("Modes: image, video. Type 'exit' to quit.\n")

    while True:
        mode = input("Mode [image/video]: ").strip().lower()
        if mode == "exit":
            break

        prompt = input("Prompt: ")

        if mode == "image":
            generate_image(prompt)
        elif mode == "video":
            generate_video(prompt)
        else:
            print("Unknown mode.\n")

import fitz  # PyMuPDF
import tkinter as tk
from tkinter import filedialog
from tkinter import ttk
from PIL import Image, ImageTk
import io

pdf_doc = None
current_page_index = 0
img_tk = None

crop_rect = [0, 0, 0, 0]
drawing = False

RENDER_ZOOM = 1.25   # High resolution
scale_factor = 1.0  # How much the image is scaled down to fit screen


# -----------------------------
# LOAD PDF
# -----------------------------
def load_pdf():
    global pdf_doc, current_page_index
    path = filedialog.askopenfilename(
        title="Select PDF",
        filetypes=[("PDF Files", "*.pdf")]
    )
    if not path:
        return

    pdf_doc = fitz.open(path)
    current_page_index = 0
    show_page()


# -----------------------------
# RENDER PAGE (FIT TO SCREEN)
# -----------------------------
def show_page():
    global img_tk, crop_rect, scale_factor

    if pdf_doc is None:
        return

    page = pdf_doc[current_page_index]

    # High-resolution render
    mat = fitz.Matrix(RENDER_ZOOM, RENDER_ZOOM)
    pix = page.get_pixmap(matrix=mat)

    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

    # Screen size
    screen_w = root.winfo_screenwidth() - 100
    screen_h = root.winfo_screenheight() - 200

    # Compute proportional scale
    scale_factor = min(screen_w / pix.width, screen_h / pix.height)

    new_w = int(pix.width * scale_factor)
    new_h = int(pix.height * scale_factor)

    img = img.resize((new_w, new_h), Image.LANCZOS)

    # Resize window to match scaled image
    root.geometry(f"{new_w}x{new_h+120}")

    canvas.config(width=new_w, height=new_h)

    img_tk = ImageTk.PhotoImage(img)
    canvas.delete("all")
    canvas.create_image(0, 0, anchor="nw", image=img_tk)

    crop_rect = [0, 0, 0, 0]

    status_label.config(text=f"Viewing page {current_page_index+1} / {len(pdf_doc)}")


# -----------------------------
# PAGE NAVIGATION
# -----------------------------
def next_page():
    global current_page_index
    if pdf_doc and current_page_index < len(pdf_doc) - 1:
        current_page_index += 1
        show_page()


def prev_page():
    global current_page_index
    if pdf_doc and current_page_index > 0:
        current_page_index -= 1
        show_page()


# -----------------------------
# CROP RECTANGLE DRAWING
# -----------------------------
def start_draw(event):
    global drawing, crop_rect
    drawing = True
    crop_rect = [event.x, event.y, event.x, event.y]


def draw_rect(event):
    global crop_rect
    if not drawing:
        return
    crop_rect[2] = event.x
    crop_rect[3] = event.y
    render_overlay()


def stop_draw(event):
    global drawing
    drawing = False


def render_overlay():
    canvas.delete("overlay")
    if img_tk:
        canvas.create_image(0, 0, anchor="nw", image=img_tk, tags="overlay")

    x1, y1, x2, y2 = crop_rect
    canvas.create_rectangle(x1, y1, x2, y2, outline="red", width=2, tags="overlay")


# -----------------------------
# EXPORT WITH PROGRESS BAR
# -----------------------------
def export_all():
    if pdf_doc is None:
        return

    x1, y1, x2, y2 = crop_rect
    if x1 == x2 or y1 == y2:
        status_label.config(text="No crop rectangle selected")
        return

    # Convert scaled coords → real PDF coords
    real_x1 = int(x1 / scale_factor)
    real_y1 = int(y1 / scale_factor)
    real_x2 = int(x2 / scale_factor)
    real_y2 = int(y2 / scale_factor)

    save_path = filedialog.asksaveasfilename(
        title="Save Cropped PDF As",
        defaultextension=".pdf",
        filetypes=[("PDF Files", "*.pdf")]
    )
    if not save_path:
        return

    new_pdf = fitz.open()
    total_pages = len(pdf_doc)

    progress_bar["value"] = 0
    progress_bar["maximum"] = total_pages
    status_label.config(text="Exporting...")

    for i, p in enumerate(pdf_doc):
        mat = fitz.Matrix(RENDER_ZOOM, RENDER_ZOOM)
        pix = p.get_pixmap(matrix=mat)

        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        crop = img.crop((real_x1, real_y1, real_x2, real_y2))

        buf = io.BytesIO()
        crop.save(buf, format="PNG")
        img_bytes = buf.getvalue()

        rect = fitz.Rect(0, 0, crop.width, crop.height)
        new_page = new_pdf.new_page(width=crop.width, height=crop.height)
        new_page.insert_image(rect, stream=img_bytes)

        progress_bar["value"] = i + 1
        root.update_idletasks()

    new_pdf.save(save_path)
    new_pdf.close()

    status_label.config(text="Export complete!")


# -----------------------------
# TKINTER UI
# -----------------------------
root = tk.Tk()
root.title("PDF Crop Tool")

# TOP TOOLBAR
top_bar = tk.Frame(root)
top_bar.pack(side="top", fill="x")

tk.Button(top_bar, text="Open PDF", command=load_pdf).pack(side="left")
tk.Button(top_bar, text="Prev Page", command=prev_page).pack(side="left")
tk.Button(top_bar, text="Next Page", command=next_page).pack(side="left")
tk.Button(top_bar, text="Export Cropped PDF", command=export_all).pack(side="left")

# PROGRESS + STATUS
progress_bar = ttk.Progressbar(root, length=400)
progress_bar.pack(side="top", pady=5)

status_label = tk.Label(root, text="Load a PDF to begin")
status_label.pack(side="top")

# CANVAS
canvas = tk.Canvas(root, bg="black")
canvas.pack(side="top", fill="both", expand=True)

canvas.bind("<ButtonPress-1>", start_draw)
canvas.bind("<B1-Motion>", draw_rect)
canvas.bind("<ButtonRelease-1>", stop_draw)

root.mainloop()

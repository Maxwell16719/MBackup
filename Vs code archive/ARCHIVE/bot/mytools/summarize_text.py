def run(path):
    try:
        text = open(path, "r", encoding="utf-8").read()
    except:
        return "Cannot open file."

    lines = text.split("\n")
    first = lines[0] if lines else ""
    return f"Summary:\n{first[:200]}..."

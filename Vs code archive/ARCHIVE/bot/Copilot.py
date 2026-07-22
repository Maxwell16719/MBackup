import json
import os
from ARCHIVE.bot.mytools import file_search
from ARCHIVE.bot.mytools import summarize_text

MEMORY_FILE = "memory.json"

class LocalAgent:
    def __init__(self):
        self.memory = self.load_memory()

    def load_memory(self):
        if not os.path.exists(MEMORY_FILE):
            return {"facts": []}
        return json.load(open(MEMORY_FILE, "r"))

    def save_memory(self):
        json.dump(self.memory, open(MEMORY_FILE, "w"), indent=4)

    def remember(self, text):
        self.memory["facts"].append(text)
        self.save_memory()

    def think(self, message):
        msg = message.lower()

        # Commands
        if msg.startswith("search "):
            folder = msg.replace("search ", "")
            return file_search.run(folder)

        if msg.startswith("summarize "):
            path = msg.replace("summarize ", "")
            return summarize_text.run(path)

        if msg.startswith("remember "):
            fact = msg.replace("remember ", "")
            self.remember(fact)
            return f"Stored in memory: {fact}"

        # Default response
        return f"I received: {message}. Add commands like search, summarize, remember."

agent = LocalAgent()

if __name__ == "__main__":
    while True:
        user = input("You: ")
        print("Agent:", agent.think(user))

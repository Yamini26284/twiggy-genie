import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
reply = model.invoke("Reply in one short line: suggest a spicy vegetarian Indian dish.")
print(reply.text)
print(reply.usage_metadata)
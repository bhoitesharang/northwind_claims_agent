import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

print("API key found:", api_key is not None)

client = OpenAI(api_key=api_key)

response=client.responses.create(model="gpt-5.6",input="Reply only with: Northwind API connection successful.")

print(response.output_text)
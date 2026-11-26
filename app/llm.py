from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

#Connecting to the API with retry options
client = genai.Client(http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=3, initial_delay=2)))

#Models used for generation, if first fails next one in the list will be used.
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


#If model gets overloaded or fails, this function will try the next model
def generate(contents, config=None):
    for model in MODELS:
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except errors.APIError:
            if model == MODELS[-1]:
                raise

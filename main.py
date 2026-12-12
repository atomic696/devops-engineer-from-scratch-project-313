from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
import uvicorn

app = FastAPI()


@app.get("/ping", response_class=PlainTextResponse)
def ping() -> str:
    return "pong"


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080)
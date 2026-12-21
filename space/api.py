"""Local API for the web client. Production Gradio calls the same service."""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, StrictInt
from space.service import load_service

app = FastAPI(title="Route Atlas")
app.add_middleware(GZipMiddleware,minimum_size=2048)
service, reveal = load_service()


class Pair(BaseModel):
    a: StrictInt
    b: StrictInt


@app.get("/api/pairs")
def catalog():
    return service.catalog


@app.post("/api/compare")
def compare(pair: Pair):
    try:
        return service.compare(pair.a,pair.b)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error


@app.post("/api/reveal")
def record(pair: Pair):
    try:
        return reveal(pair.a,pair.b)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error

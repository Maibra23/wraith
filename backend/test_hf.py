"""Test HuggingFace client (Router API). Run from backend: python test_hf.py

Your HF token must have 'Inference Providers' permission (fine-grained).
Create one: https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained
"""
import asyncio
import os
import sys
sys.path.insert(0, "src")

# Token: set via env HF_TOKEN or paste here for local test only
os.environ.setdefault("HF_TOKEN", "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")

from llm import HuggingFaceClient


async def main():
    print("HF client test (Router API)...")
    client = HuggingFaceClient()
    try:
        out = await client.complete("How many 'G's in 'huggingface'?", max_tokens=50)
        print("complete:", repr(out))
        schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
        j = await client.complete_json("Reply with one word: capital of France?", schema=schema)
        print("complete_json:", j)
        print("OK")
    except RuntimeError as e:
        if "403" in str(e) or "Inference Providers" in str(e):
            print("Token needs Inference Providers permission. Create a new token:")
            print("https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained")
        raise
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())

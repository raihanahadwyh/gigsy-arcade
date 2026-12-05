"""Entry point used when a service is frozen into a stand-alone program for the Player build."""
import os
import sys

if getattr(sys, "frozen", False):
    os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")

import uvicorn  # noqa: E402

import main  # noqa: E402  (the service's own main.py, found through --paths at build time)

if __name__ == "__main__":
    uvicorn.run(main.app, host="127.0.0.1", port=int(os.environ.get("PORT", "8300")), log_level="warning",
                proxy_headers=False, server_header=False)

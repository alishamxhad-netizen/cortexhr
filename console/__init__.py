"""CortexHR Insights Console (CX-19): a web page where people use the live CortexHR API without writing code.

The console holds no model and no data of its own. Every answer comes from the API at CORTEXHR_API_URL, and every
answer carries the label "AI-generated, for human review".

    python -m console                     # http://127.0.0.1:7860, talking to the API at CORTEXHR_API_URL
"""
__version__ = "1.0.0"
CONSOLE_VERSION = f"console-{__version__}"

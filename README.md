# Indian Legal Assistant

LLM-based intelligent legal assistance system for Indian laws.

## Repository Layout

```text
ThinkXHackathon-main/
├── README.md
└── ipc-llama-rag/
	├── api.py
	├── main.py
	├── rag_engine.py
	├── vector_store.py
	├── data_loader.py
	├── pdf_generator.py
	├── pdf_processor.py
	├── speech_transcriber.py
	├── query_validator.py
	├── email_service.py
	├── config.py
	├── database.py
	├── requirements.txt
	├── setup.bat
	├── run.bat
	├── README.md
	└── static/
		├── index.html
		├── login.html
		├── forgot-password.html
		├── reset-password.html
		└── verify-otp.html
```

## How To Run

1. Open the `ipc-llama-rag` folder.
2. Install the dependencies from `requirements.txt`.
3. Start Ollama and pull the `llama3` model.
4. Run `main.py` to launch the FastAPI app.

The detailed setup and API documentation live in [`ipc-llama-rag/README.md`](ipc-llama-rag/README.md).

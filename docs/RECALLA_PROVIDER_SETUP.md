# Configure a Recalla provider

Recalla starts in rule-based mode. The repository uses lightweight HTTPS requests and the existing Django environment settings. Enter secrets in the backend environment only. The model variables are intentionally blank in the example file so the operator can select a model available to their own free-tier project.

## Google Gemini

1. Sign in to Google AI Studio and open **API keys**. Create or select a dedicated project and create an API key for the Gemini API. Keep the project on the Free tier without Cloud Billing attached.
2. Check the project’s model access and quota in Google AI Studio. Google lists input and output on the Free tier for `gemini-3.5-flash-lite`. Access and allocation vary by account, project and region. If the project cannot use it free of charge, choose another confirmed compatible model or use the rule-based mode. [Google AI Studio setup](https://aistudio.google.com/docs/get-started) · [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
3. Set these variables in the Django host’s secret store or in your private `backend/.env` for local development.

```dotenv
RECALLA_ENABLED=true
RECALLA_MODE=cloud
RECALLA_EXTERNAL_ALLOWED=true
RECALLA_PRIMARY_PROVIDER=gemini
RECALLA_SECONDARY_PROVIDER=
GEMINI_API_KEY=<key from your Free-tier project>
GEMINI_MODEL=gemini-3.5-flash-lite
OLLAMA_ENABLED=false
```

4. Restart Django. In an authorized test account, open **Recalla AI → AI privacy**, allow Google Gemini, turn **Personal context** off, and send a non-sensitive prompt such as “Explain a FIFO queue with a three-item example.” Verify the reply shows **Cloud AI · Google Gemini**. The status endpoint shows configuration presence, while a successful labeled reply confirms generation. Recalla uses the official GenerateContent API with JSON output. [Gemini API reference](https://aistudio.google.com/api-reference/generate-content)

## Optional Groq

Create an API key in a GroqCloud organization on the Free tier. Check the Console’s actual model and rate limits before enabling generation. For example, `openai/gpt-oss-20b` is documented for Chat Completions and JSON output. Verify it is available on your organization’s free allocation before using it. [Groq billing tiers](https://console.groq.com/docs/billing-faqs) · [Groq limits](https://console.groq.com/docs/rate-limits) · [Groq model](https://console.groq.com/docs/model/openai/gpt-oss-20b)

Set `GROQ_API_KEY` and `GROQ_MODEL`. For a Groq-only setup use `RECALLA_MODE=cloud` and `RECALLA_PRIMARY_PROVIDER=groq`. For cloud failover, set `RECALLA_MODE=hybrid`, keep `RECALLA_PRIMARY_PROVIDER=gemini` and set `RECALLA_SECONDARY_PROVIDER=groq`. A user must separately allow Groq in AI privacy before their prompts can be routed to it.

## Optional Ollama

Run an Ollama service you control with cloud processing disabled, and select a locally installed, offline model. For a local installation set `OLLAMA_NO_CLOUD=1` on the Ollama service and keep its listener private. Set `RECALLA_MODE=local`, `OLLAMA_ENABLED=true`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, and `OLLAMA_MODEL=<your installed local model>` in Django. A trusted remote private Ollama endpoint must use HTTPS. For hybrid mode use `ollama` as an explicitly selected primary or secondary provider. [Ollama local-only setup](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) · [Ollama chat API](https://docs.ollama.com/api/chat)

A missing key or invalid endpoint configuration leaves rule-based guidance available. If configured cloud replies fail, confirm the model access and project or organization quota in the provider console. A secret being present is not proof it grants generation access. Keep both services on free-tier accounts with billing off. Recalla cannot determine an account’s billing tier from a generation response. Quotas are finite, and the application neither attaches billing accounts nor upgrades provider plans.

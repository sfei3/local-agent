# Local Assistant

Double-click **Start Assistant.cmd**. Ollama must be running with `qwen2.5:7b-instruct` installed.

Install the Python dependencies with `python -m pip install -r requirements.txt`. Start Ollama and run `ollama pull qwen2.5:7b-instruct` before the first launch.

## First steps

### Workspace tools

Click **Choose workspace** to select a folder this session may read and edit. It includes subfolders; use relative paths. **Disconnect** removes access. Selection resets on restart. Workspace access is app-enforced, not an operating-system sandbox. No code execution is exposed.

Examples:
- `List files in my workspace.`
- `Read notes.txt and fix the spelling. Show the change before saving.`
- `Create summary.pdf with a title and three paragraphs about our project.`
- `Read report.docx and replace Old budget with New budget.`

Every write displays a scrollable text preview for approval. Existing files receive a uniquely named `.bak` backup beside the original. Files changed since preview are rejected. Hidden files, linked paths, and paths outside the selected folder are excluded. Text edits use UTF-8 and are limited to supported text/code extensions. They do not run the code.

PDF creation supports simple Western-language text with automatic page breaks, not image generation or complex layouts. Word editing supports `.docx` body paragraphs and table cells, matching text within a single formatted run. Headers, footers, text boxes, tracked changes, and legacy `.doc` files are outside this first version. Review final document layout in your PDF/Word viewer; the preview shows content, not rendered page layout.

1. Ask a question. Use Send or Ctrl+Enter.
2. Import `.pdf`, UTF-8 `.txt` or `.md` documents, each under 50 MB. PDFs may contain up to 500 pages.
3. Ask `Search my documents for <specific keywords> and cite the source`.
4. Ask `Save a note titled Weekend plan with content: Walk in the park`.
5. Ask `Add a task to review my project tomorrow`, then approve the proposed change.
6. Use View notes / View tasks to inspect saved results. Ask to mark a task complete by ID.
7. Ask `What does report.pdf say about the project budget? Cite the page.` Use the actual imported filename.
8. Ask `Check my CPU, GPU and RAM` to query Windows through a fixed read-only hardware tool.

## Data and limits

- Model inference uses only http://127.0.0.1:11434. The app makes no external network calls.
- Notes and tasks are stored unencrypted in `assistant.sqlite3`; imported files are copied into `documents/`. Back up these together.
- Conversations and full message transcripts are saved locally in `assistant.sqlite3`. Use the conversation dropdown to reopen a chat; the app opens the most recently updated conversation on startup. New chat preserves existing conversations. Chats from older versions were never saved and cannot be recovered by this update.
- Older messages are automatically summarized locally before a growing conversation exceeds an estimated history budget. The rolling summary plus recent messages is sent to the model; full original transcripts remain available in the UI. View memory shows the summary for the selected conversation. Memory is specific to that conversation, not shared across chats.
- Context budgeting uses a conservative text-size estimate, not exact model token counts. Large tool results are shortened and overly large requests ask you to narrow the question. Summaries can omit details or contain mistakes; save essential facts as notes and consult original messages when precision matters.
- Failed model requests are recorded. If summary generation fails, original messages and the last valid memory remain intact. A forced exit during inference may leave a saved user message without a response.
- Retrieval is keyword-based with cited snippets, not semantic embedding search. PDF text is extracted locally with page numbers. Images, diagrams and table layout are not interpreted. Scanned-only files need OCR; mixed PDFs warn about pages without text. Password-protected PDFs must be unlocked before import. Word, OCR and voice are not supported yet.
- The model can list imported documents and read individual pages. Long answers may cover only excerpts; request specific sections rather than assuming a full-document review.
- Computer access is provided by explicit tools: hardware queries, imported-document reading, and selected-workspace file tools. There is no unrestricted disk access or arbitrary command execution.
- Due dates are text labels, not scheduled reminders. No email, calendar, shell or browser tools are exposed.
- All model-proposed writes require confirmation. Documents are treated as untrusted content; inspect proposed changes before approval.
- One request runs at a time. Requests can take up to three minutes per model call. Closing the app stops waiting, but previously approved changes remain saved.
- Model replies can be wrong. The saved-data views show actual database contents.

## Troubleshooting

Open Ollama from the Start menu. In PowerShell, `ollama list` should show `qwen2.5:7b-instruct`. If missing, run `ollama pull qwen2.5:7b-instruct` (downloads model data). Then reopen the assistant.

Run tests with `python -m unittest discover -v`.


const $ = (id) => document.getElementById(id);


// =================================================
// 1. CHAT MESSAGE DISPLAY
// =================================================

function addBubble(text, who) {

    const div = document.createElement("div");

    div.className = `bubble ${who}`;
    div.textContent = text;

    $("chat-box").appendChild(div);

    $("chat-box").scrollTop =
        $("chat-box").scrollHeight;

    return div;
}


// =================================================
// 2. DISPLAY CITATIONS CORRECTLY
// =================================================

function formatCitations(citations) {

    if (!Array.isArray(citations) || citations.length === 0) {
        return "";
    }

    const uniqueCitations = [];
    const seen = new Set();

    citations.forEach((citation) => {

        // Handle both object and string citation formats
        let sourceText = "";

        if (typeof citation === "string") {
            sourceText = citation;
        }

        else if (citation && typeof citation === "object") {

            const filename =
                citation.source || citation.filename || "Unknown document";

            const page =
                citation.page || citation.page_number || "Unknown";

            sourceText = `${filename} — Page ${page}`;
        }

        if (sourceText && !seen.has(sourceText)) {
            seen.add(sourceText);
            uniqueCitations.push(sourceText);
        }
    });

    if (!uniqueCitations.length) {
        return "";
    }

    return "\n\nRetrieved sources:\n" +
        uniqueCitations.map(source => `• ${source}`).join("\n");
}


// =================================================
// 3. LOAD INDEXED DOCUMENTS
// =================================================


async function loadDocuments() {
    try {
        const response = await fetch("/api/schemes");

        if (!response.ok) {
            throw new Error("Could not fetch documents.");
        }

        const data = await response.json();

        const documentsList = $("documents");
        documentsList.innerHTML = "";

        const indexedDocuments = data.indexed_documents || [];

        if (indexedDocuments.length === 0) {
            documentsList.innerHTML =
                "<li>No documents indexed yet.</li>";
            return;
        }

        indexedDocuments.forEach((item) => {

            const li = document.createElement("li");

            if (typeof item === "string") {
                li.textContent = item;
            } else {
                li.textContent =
                    item.filename || item.source || "Unknown document";
            }

            documentsList.appendChild(li);
        });

    } catch (error) {
        console.error("Document loading error:", error);

        $("documents").innerHTML =
            "<li>Could not load document list.</li>";
    }
}


// =================================================
// 4. PDF UPLOAD AND INDEXING
// =================================================

$("upload-form").addEventListener("submit", async (e) => {

    e.preventDefault();

    const file = $("pdf-file").files[0];

    if (!file) {
        $("upload-status").textContent =
            "Please select a PDF file first.";
        return;
    }

    $("upload-status").textContent =
        "Uploading and indexing PDF. Please wait...";

    const body = new FormData();

    body.append("file", file);

    try {

        const response = await fetch("/api/upload", {
            method: "POST",
            body
        });

        const data = await response.json();

        $("upload-status").textContent =
            data.message || data.error || "Upload completed.";

        if (response.ok) {
            await loadDocuments();
        }

    } catch (error) {

        $("upload-status").textContent =
            "Upload failed. Check the Flask terminal.";

        console.error("Upload error:", error);
    }
});


// =================================================
// 5. CHAT WITH YOJANASAHAYAK AI
// =================================================

$("chat-form").addEventListener("submit", async (e) => {

    e.preventDefault();

    const question = $("question").value.trim();

    if (!question) return;

    // Display user question
    addBubble(question, "user");

    $("question").value = "";

    // Display loading message
    const thinking = addBubble(
        "Thinking... Searching your document and generating an answer.",
        "assistant"
    );

    const askButton =
        $("chat-form").querySelector('button[type="submit"]');

    if (askButton) {
        askButton.disabled = true;
        askButton.textContent = "Please wait...";
    }

    try {

        const response = await fetch("/api/chat", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                question: question,

                language: $("language").value

            })
        });

        const data = await response.json();

        if (!response.ok) {

            thinking.textContent =
                data.error || "Something went wrong.";

            return;
        }

        // Display generated answer
        const answer =
            data.answer || "No answer returned.";

        // Display citations in readable format
        const citations =
            formatCitations(data.citations);

        thinking.textContent = answer + citations;

    } catch (error) {

        thinking.textContent =
            "Could not contact the application. " +
            "Check that Flask and Ollama are running.";

        console.error("Chat error:", error);

    } finally {

        if (askButton) {
            askButton.disabled = false;
            askButton.textContent = "Ask";
        }

        $("chat-box").scrollTop =
            $("chat-box").scrollHeight;
    }
});


// =================================================
// 6. ELIGIBILITY CHECKER
// =================================================

$("check-eligibility").addEventListener("click", async () => {

    const profile = {

        age: $("age").value,

        state: $("state").value,

        occupation: $("occupation").value,

        income: $("income").value

    };

    const resultsContainer =
        $("eligibility-results");

    resultsContainer.textContent =
        "Checking eligibility...";

    try {

        const response = await fetch("/api/eligibility", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(profile)

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Eligibility check failed."
            );
        }

        resultsContainer.innerHTML = "";

        const results = data.results || [];

        if (!results.length) {

            resultsContainer.textContent =
                "No eligibility results available.";

            return;
        }

        results.forEach((item) => {

            const div = document.createElement("div");

            div.className = "result";

            const title = document.createElement("strong");

            title.textContent =
                `${item.name} — ${item.status}`;

            const reason = document.createElement("p");

            reason.textContent =
                item.reason || "No additional information.";

            div.append(title, reason);

            if (item.source_url) {

                const link = document.createElement("a");

                link.href = item.source_url;

                link.target = "_blank";

                link.rel = "noopener noreferrer";

                link.textContent = "Official website";

                div.appendChild(link);
            }

            resultsContainer.appendChild(div);

        });

    } catch (error) {

        resultsContainer.textContent =
            error.message || "Could not check eligibility.";

        console.error("Eligibility error:", error);
    }
});


// =================================================
// 7. INITIALIZE APPLICATION
// =================================================

loadDocuments();

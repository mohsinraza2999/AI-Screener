const form = document.getElementById("screening-form");
const parserInput = document.getElementById("parser");
const apiKeyInput = document.getElementById("api_key");
const filesInput = document.getElementById("cv");
const submitButton = document.getElementById("submit-button");
const statusMessage = document.getElementById("status");
const resultsSection = document.getElementById("results");
const summary = document.getElementById("summary");
const candidateList = document.getElementById("candidate-list");

function updateApiKeyRequirement() {
  apiKeyInput.required = parserInput.value === "llm";
}

function addDetail(container, label, value) {
  if (!value || (Array.isArray(value) && value.length === 0)) {
    return;
  }

  const detail = document.createElement("p");
  const title = document.createElement("strong");
  title.textContent = `${label}: `;
  detail.append(title, document.createTextNode(Array.isArray(value) ? value.join(", ") : value));
  container.appendChild(detail);
}

function renderCandidate(candidate, index) {
  const card = document.createElement("article");
  card.className = "candidate-card";

  const heading = document.createElement("h3");
  heading.textContent = candidate.name || candidate.candidate_id || `Candidate ${index + 1}`;
  card.appendChild(heading);

  if (candidate.candidate_id && candidate.name) {
    addDetail(card, "Resume", candidate.candidate_id);
  }
  addDetail(card, "Email", candidate.email);
  addDetail(card, "Phone", candidate.phone);
  addDetail(card, "Experience", `${candidate.experience_years} years`);
  addDetail(card, "Education", candidate.education);
  addDetail(card, "Skills", candidate.skills);

  const scores = document.createElement("p");
  scores.className = "scores";
  scores.textContent =
    `Match ${(candidate.final_score * 100).toFixed(1)}% · ` +
    `Skills ${(candidate.skill_score * 100).toFixed(1)}% · ` +
    `Experience ${(candidate.experience_score * 100).toFixed(1)}%`;
  card.appendChild(scores);
  return card;
}

function errorText(detail) {
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).join("; ");
  }
  return typeof detail === "string" ? detail : "The request could not be completed.";
}

parserInput.addEventListener("change", updateApiKeyRequirement);
updateApiKeyRequirement();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusMessage.textContent = "";
  resultsSection.hidden = true;

  const files = Array.from(filesInput.files || []);
  if (files.length === 0) {
    statusMessage.textContent = "Choose at least one PDF or DOCX resume.";
    return;
  }
  if (files.length > 10) {
    statusMessage.textContent = "Upload no more than 10 resumes at a time.";
    return;
  }

  submitButton.disabled = true;
  statusMessage.textContent = "Screening resumes…";

  try {
    const response = await fetch("/screen-candidate", {
      method: "POST",
      body: new FormData(form),
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error(`The server returned an invalid response (${response.status}).`);
    }

    if (!response.ok) {
      throw new Error(errorText(data.detail));
    }
    if (!Array.isArray(data.results) || typeof data.summary !== "string") {
      throw new Error("The server response did not contain screening results.");
    }

    summary.textContent = data.summary;
    candidateList.replaceChildren(...data.results.map(renderCandidate));
    resultsSection.hidden = false;
    statusMessage.textContent = `Screening complete: ${data.results.length} candidate(s).`;
  } catch (error) {
    statusMessage.textContent = error.message || "Unable to contact the screening service.";
  } finally {
    submitButton.disabled = false;
  }
});

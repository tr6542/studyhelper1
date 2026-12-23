// Runs in the browser. It sends what you type to our server (app.py) and shows
// the reply. It never talks to Claude directly, because anyone can read the code
// in a web page and would be able to steal the API key.

const notesForm = document.querySelector("#notes-form");
const questionsSection = document.querySelector("#questions");
const questionTemplate = document.querySelector("#question-template");

notesForm.addEventListener("submit", (event) => {
  event.preventDefault(); // stop the browser from reloading the page
  runForm(notesForm, "Reading your notes and writing questions. This can take a minute.", async () => {
    // FormData collects every field in the form, including the files.
    const result = await send("/api/questions", { body: new FormData(notesForm) });
    showQuestions(result.study_id, result.questions);
  });
});

function showQuestions(studyId, questions) {
  const cards = questions.map((question, index) => {
    const card = questionTemplate.content.cloneNode(true).querySelector("form");
    card.querySelector(".topic").textContent = question.topic;
    card.querySelector("h2").textContent = question.question;

    card.addEventListener("submit", (event) => {
      event.preventDefault();
      runForm(card, "Comparing your explanation with your notes.", async () => {
        const feedback = await send("/api/feedback", {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            study_id: studyId,
            question_index: index,
            answer: card.querySelector("textarea").value,
          }),
        });
        showFeedback(card.querySelector(".feedback"), feedback);
      });
    });
    return card;
  });

  questionsSection.replaceChildren(...cards);
  questionsSection.scrollIntoView({ behavior: "smooth" });
}

function showFeedback(box, feedback) {
  const corrections = feedback.corrections.map((c) => `You said: ${c.student_said}\n${c.correction}`);

  const example = document.createElement("details");
  example.append(element("summary", "Show an example answer"), element("p", feedback.example_answer));

  box.replaceChildren(
    element("h3", feedback.rating),
    element("p", feedback.summary),
    ...list("What you got right", feedback.strengths),
    ...list("What to correct", corrections),
    ...list("What you left out", feedback.missing_points),
    ...list("How to improve it", feedback.next_steps),
    example,
  );
  box.hidden = false;
}

// --- Helpers ---------------------------------------------------------------

// Send a request to our server. Throws an Error with a readable message on failure.
async function send(url, options) {
  let response;
  try {
    response = await fetch(url, { method: "POST", ...options });
  } catch {
    throw new Error("Couldn't reach the app. Is app.py still running?");
  }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error ?? "Something went wrong in the app. Check the terminal.");
  return result;
}

// Do some work for a form: lock its button, show a message, and show any error.
async function runForm(form, message, work) {
  const button = form.querySelector("button");
  const status = form.querySelector(".status");
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = message;
  try {
    await work();
    status.textContent = "";
  } catch (error) {
    status.classList.add("error");
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

// textContent always shows text as plain text, so nothing in the notes or in
// Claude's reply can run as code on the page.
function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

// A heading and a bulleted list, or nothing at all when there are no items.
function list(title, items) {
  if (items.length === 0) return [];
  const bullets = document.createElement("ul");
  bullets.append(...items.map((item) => element("li", item)));
  return [element("h4", title), bullets];
}

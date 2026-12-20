import { useEffect, useRef, useState, type FormEvent } from "react";
import { createQuiz, getQuizSize, type DocumentInfo, type QuizQuestion } from "./api";

type Game =
  | { kind: "playing"; questions: QuizQuestion[]; index: number; chosen: number | null; score: number }
  | { kind: "done"; questions: QuizQuestion[]; score: number };

// Each document's quiz is kept in the browser, so it is still there after opening another panel or reloading,
// until the user generates a new one.
const storageKey = (id: string) => `quiz:${id}`;

function loadQuiz(id: string): Game | null {
  try {
    const game = JSON.parse(localStorage.getItem(storageKey(id)) ?? "null");
    return game?.kind === "playing" || game?.kind === "done" ? game : null;
  } catch {
    return null;
  }
}

function saveQuiz(id: string, game: Game) {
  localStorage.setItem(storageKey(id), JSON.stringify(game));
}

export function forgetQuiz(id: string) {
  localStorage.removeItem(storageKey(id));
}

// A quiz being written keeps going when the panel closes, and shows when it opens again.
const writing = new Map<string, { count: number; game: Promise<Game> }>();

function writeQuiz(id: string, count: number) {
  let job = writing.get(id);
  if (!job) {
    const game = createQuiz(id, count).then((questions) => {
      const fresh: Game = { kind: "playing", questions, index: 0, chosen: null, score: 0 };
      saveQuiz(id, fresh);
      return fresh;
    });
    job = { count, game };
    writing.set(id, job);
    game.finally(() => writing.delete(id)).catch(() => {});
  }
  return job;
}

/** Multiple-choice questions about one document, shown beside the chat and kept out of the conversation. */
export default function Quiz({ document, onOpenPage, onClose }: {
  document: DocumentInfo;
  onOpenPage: (page: number) => void; // shows the page in the preview, which leads back to the quiz
  onClose: () => void;
}) {
  const [game, setGame] = useState<Game | null>(() => loadQuiz(document.id));
  const [pending, setPending] = useState<number | null>(null); // questions being written
  const [choosing, setChoosing] = useState(false); // the count form shown over a kept quiz
  const [count, setCount] = useState<number | null>(null);
  const [max, setMax] = useState(20);
  const [error, setError] = useState("");
  const shownId = useRef(document.id);

  // Shows the quiz once it is written, unless another document's quiz is open by then.
  function follow(id: string, job: { count: number; game: Promise<Game> }) {
    setPending(job.count);
    job.game.then(
      (fresh) => {
        if (shownId.current !== id) return;
        setGame(fresh);
        setPending(null);
      },
      (reason: Error) => {
        if (shownId.current !== id) return;
        setError(reason.message);
        setPending(null);
        setChoosing(true);
      },
    );
  }

  useEffect(() => {
    let current = true;
    shownId.current = document.id;
    setGame(loadQuiz(document.id));
    setPending(null);
    setChoosing(false);
    setCount(null);
    setError("");
    const job = writing.get(document.id);
    if (job) follow(document.id, job);
    getQuizSize(document.id).then(
      (size) => {
        if (!current) return;
        setCount(size.suggested_questions);
        setMax(size.max_questions);
      },
      (reason: Error) => current && setError(reason.message),
    );
    return () => { current = false; };
  }, [document.id]);

  function update(next: Game) {
    setGame(next);
    saveQuiz(document.id, next);
  }

  function start(event?: FormEvent) {
    event?.preventDefault();
    if (!count) return;
    setError("");
    setChoosing(false);
    follow(document.id, writeQuiz(document.id, count));
  }

  function choose(option: number) {
    if (game?.kind !== "playing" || game.chosen !== null) return;
    const right = option === game.questions[game.index].answer;
    update({ ...game, chosen: option, score: game.score + (right ? 1 : 0) });
  }

  function next() {
    if (game?.kind !== "playing") return;
    if (game.index + 1 < game.questions.length) update({ ...game, index: game.index + 1, chosen: null });
    else update({ kind: "done", questions: game.questions, score: game.score });
  }

  // What the panel shows: the questions being written, the count form, or the kept quiz.
  const stage = pending !== null ? "writing" : !game || choosing ? "setup" : game.kind;

  const pageLink = (page: number) => (
    <button type="button" className="cite" onClick={() => onOpenPage(page)}>page {page}</button>
  );

  return (
    <section className="preview quiz" aria-label={`Quiz on ${document.name}`} aria-busy={stage === "writing"}>
      <header>
        <h2 title={`Quiz on ${document.name}`}>Quiz on {document.name}</h2>
        {stage === "playing" && game?.kind === "playing" && (
          <span className="progress">{game.index + 1} / {game.questions.length}</span>
        )}
        {(stage === "playing" || stage === "done") && (
          <button type="button" title="Generate new quiz" onClick={() => setChoosing(true)}>New quiz</button>
        )}
        <button type="button" onClick={onClose}>Close</button>
      </header>
      <div className="summary-body">
        {error && <p className="error" role="alert">{error}</p>}

        {stage === "setup" && count !== null && (
          <form className="quiz-setup" onSubmit={start}>
            <p>Test what you know of this document with multiple-choice questions written from passages across it.</p>
            <p className="hint">Up to {max} {max === 1 ? "question" : "questions"} for this document: each one comes from a passage of its own.</p>
            <label>
              Questions
              <input
                type="number"
                min={1}
                max={max}
                value={count}
                onChange={(event) => setCount(Math.min(max, Math.max(1, Number(event.target.value) || 1)))}
              />
            </label>
            <div className="quiz-buttons">
              <button type="submit" className="primary">{game ? "Generate new quiz" : "Start quiz"}</button>
              {game && (
                <button type="button" onClick={() => { setChoosing(false); setError(""); }}>Back to current quiz</button>
              )}
            </div>
            {game && <p className="hint">The new quiz replaces the current one.</p>}
          </form>
        )}
        {stage === "setup" && count === null && !error && <p className="hint">Measuring the document…</p>}

        {stage === "writing" && (
          <p className="hint">
            Writing {pending} {pending === 1 ? "question" : "questions"}. This can take a minute or two; you can open other panels meanwhile.
          </p>
        )}

        {stage === "playing" && game?.kind === "playing" && (() => {
          const question = game.questions[game.index];
          const answered = game.chosen !== null;
          return (
            <div className="quiz-question">
              <p className="quiz-text">{question.question}</p>
              <ol className="options">
                {question.options.map((option, index) => {
                  const state = !answered ? "" : index === question.answer ? "right" : index === game.chosen ? "wrong" : "";
                  return (
                    <li key={index}>
                      <button
                        type="button"
                        className={state}
                        disabled={answered}
                        aria-pressed={game.chosen === index}
                        onClick={() => choose(index)}
                      >
                        <span className="letter">{"ABCD"[index]}</span>
                        {option}
                      </button>
                    </li>
                  );
                })}
              </ol>
              {answered && (
                <div className={game.chosen === question.answer ? "feedback right" : "feedback wrong"} role="status">
                  <strong>{game.chosen === question.answer ? "Correct." : `Not quite. The answer is ${"ABCD"[question.answer]}.`}</strong>{" "}
                  {question.explanation}
                  {question.page && <> See {pageLink(question.page)}.</>}
                </div>
              )}
              {answered && (
                <button type="button" className="primary" autoFocus onClick={next}>
                  {game.index + 1 < game.questions.length ? "Next question" : "See score"}
                </button>
              )}
            </div>
          );
        })()}

        {stage === "done" && game?.kind === "done" && (
          <div className="quiz-done">
            <p className="score">{game.score} / {game.questions.length}</p>
            <p>
              {game.score === game.questions.length
                ? "Every answer right."
                : game.score >= game.questions.length * 0.7
                  ? "Well done."
                  : "Worth another read."}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

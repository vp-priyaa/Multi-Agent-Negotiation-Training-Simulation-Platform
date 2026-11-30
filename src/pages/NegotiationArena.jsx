
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Send,
  Handshake,
  RotateCcw,
  Clock,
  Target,
  Trophy,
} from "lucide-react";

export default function NegotiationArena() {
  const navigate = useNavigate();

  const [simulation] = useState(() => {
    try {
      return JSON.parse(
        sessionStorage.getItem("active-negotiation-simulation")
      );
    } catch {
      return null;
    }
  });

  const [round, setRound] = useState(simulation?.mode === "ai" ? 0 : 1);
  const [offer, setOffer] = useState(50000);
  const [message, setMessage] = useState("");

  const [history, setHistory] = useState(simulation?.mode === "ai" ? [] : [
    {
      speaker: "AI Negotiator",
      text: "Welcome! Let's discuss a mutually beneficial agreement.",
      type: "ai",
    },
  ]);

  const [status, setStatus] = useState(simulation?.mode === "ai" ? "Ready" : "Negotiation in progress");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [limits, setLimits] = useState({
    target_price: 40000, max_budget: 45000, asking_price: 60000, min_price: 40000,
  });

  const maxRounds = simulation?.rounds || 5;
  const scenario = simulation?.scenario || "Salary Negotiation";
  const mode = simulation?.mode || "human";

  const runAiNegotiation = async () => {
    setRunning(true);
    setError("");
    setHistory([]);
    setRound(0);
    setStatus("Running");
    sessionStorage.removeItem("negotiation-result");
    try {
      const response = await fetch(
        `${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/api/negotiation/run`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            scenario,
            max_rounds: maxRounds,
            ...Object.fromEntries(Object.entries(limits).map(([key, value]) => [key, Number(value)])),
          }),
        }
      );
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (${response.status}).`);
      }
      const result = await response.json();
      const conversation = result.history.map((turn, index) => ({
        speaker: turn.speaker === "buyer" ? "Buyer" : "Seller",
        text: `${turn.message} [${result.evaluations[index].decision}${turn.offer != null ? `: ₹${turn.offer}` : ""}] ${result.evaluations[index].message}`,
        type: turn.speaker === "buyer" ? "human" : "ai",
      }));
      setHistory(conversation);
      setRound(result.current_round);
      setStatus(result.status);
      setError((result.warnings || []).join(" "));
      sessionStorage.setItem("negotiation-result", JSON.stringify({
        scenario, mode: "ai", status: result.status,
        outcome: result.termination_reason, rounds: result.current_round,
        finalOffer: result.final_offer, conversation, warnings: result.warnings || [], demo: false,
      }));
    } catch (err) {
      setStatus("Failed");
      setError(err.message === "Failed to fetch"
        ? "Cannot reach the backend at port 8000. Start the API and MongoDB."
        : err.message);
    } finally {
      setRunning(false);
    }
  };

  const sendMessage = () => {
    if (!message.trim()) return;

    if (status !== "Negotiation in progress") return;

    const humanMessage = {
      speaker: mode === "ai" ? "Negotiator A" : "You",
      text: message.trim(),
      type: "human",
    };

    const aiMessage = {
      speaker: "AI Negotiator",
      text:
        Number(offer) >= 55000
          ? "That is a reasonable proposal. Let's work towards an agreement."
          : "Thank you for your proposal. Could you consider improving the offer?",
      type: "ai",
    };

    setHistory((prev) => [...prev, humanMessage, aiMessage]);
    setMessage("");

    setRound((prev) => {
      const next = prev + 1;

      if (next > maxRounds) {
        setStatus("Maximum rounds reached");
      }

      return next;
    });
  };

  const acceptAgreement = () => {
    if (status !== "Negotiation in progress") return;

    const finalResult = {
      scenario,
      outcome: "Agreement reached",
      score: 85,
      rounds: Math.min(round, maxRounds),
      mode,
      completedAt: new Date().toISOString(),
      finalOffer: Number(offer),
      conversation: history,
      demo: true,
    };

    sessionStorage.setItem(
      "negotiation-result",
      JSON.stringify(finalResult)
    );

    setStatus("Agreement reached");

    setHistory((prev) => [
      ...prev,
      {
        speaker: "System",
        text: `Agreement reached at ₹${Number(offer).toLocaleString("en-IN")}.`,
        type: "system",
      },
    ]);
  };

  const reset = () => {
    setRound(mode === "ai" ? 0 : 1);
    setOffer(50000);
    setMessage("");
    setStatus(mode === "ai" ? "Ready" : "Negotiation in progress");
    setError("");

    setHistory(mode === "ai" ? [] : [
      {
        speaker: "AI Negotiator",
        text: "Welcome! Let's discuss a mutually beneficial agreement.",
        type: "ai",
      },
    ]);

    sessionStorage.removeItem("negotiation-result");
  };

  const progress = Math.min(
    100,
    (Math.min(round, maxRounds) / maxRounds) * 100
  );

  return (
    <div className="arena-page">

      {/* Header */}
      <header className="arena-header">
        <div>
          <span className="eyebrow">LIVE TRAINING WORKSPACE</span>
          <h1 className="page-title-with-emoji"><span className="page-title-emoji" aria-hidden="true">🤝</span>Negotiation Arena</h1>
          <p>
            Practice negotiation and explore strategic decisions.
          </p>
        </div>

        <span className="arena-demo">{mode === "ai" ? "AI PRICE NEGOTIATION" : "MOCK SIMULATION"}</span>
      </header>

      {/* Overview */}
      <div className="arena-overview">
        <div>
          <span>Scenario</span>
          <strong>{scenario}</strong>
        </div>

        <div>
          <span>Mode</span>
          <strong>
            {mode === "human" ? "Human vs AI demo" : "AI vs AI"}
          </strong>
        </div>

        <div>
          <span>Round</span>
          <strong>
            {Math.min(round, maxRounds)} / {maxRounds}
          </strong>
        </div>

        <div>
          <span>Status</span>
          <strong>{status}</strong>
        </div>
      </div>

      {/* Main Layout */}
      <div className="arena-layout">

        {/* Conversation */}
        <section className="arena-chat">

          <div className="arena-chat-title">
            <h2>Negotiation Conversation</h2>

            <span>
              <Clock size={15} />
              Round {Math.min(round, maxRounds)}
            </span>
          </div>

          <div className="arena-messages">
            {history.map((item, index) => (
              <div
                className={`arena-message ${item.type}`}
                key={index}
              >
                <strong>{item.speaker}</strong>
                <p>{item.text}</p>
              </div>
            ))}
          </div>

          {mode === "human" && status === "Negotiation in progress" && (
            <div className="arena-input-area">

              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage();
                  }
                }}
                placeholder="Enter your offer or negotiation message..."
              />

              <button
                onClick={sendMessage}
                disabled={!message.trim()}
              >
                <Send size={17} />
                Send
              </button>

            </div>
          )}

          {status === "Agreement reached" && (
            <div className="arena-success">
              <Trophy size={22} />
              <div>
                <strong>Agreement successfully reached!</strong>
                <p>Your negotiation result has been saved.</p>
              </div>
            </div>
          )}

          {status === "Maximum rounds reached" && (
            <div className="arena-warning">
              Maximum rounds reached. Accept an agreement or restart.
            </div>
          )}

        </section>

        {/* Sidebar */}
        <aside className="arena-sidebar">

          {mode === "ai" && (
            <div className="arena-side-card">
              <h3>AI price negotiation</h3>
              <p>Single-price negotiation; agent selections are not yet used.</p>
              {[
                ["target_price", "Buyer target"],
                ["max_budget", "Buyer maximum"],
                ["asking_price", "Seller asking price"],
                ["min_price", "Seller minimum"],
              ].map(([key, label]) => (
                <label key={key}>{label}
                  <input type="number" min="0.01" step="any" value={limits[key]}
                    disabled={running}
                    onChange={(e) => setLimits((current) => ({ ...current, [key]: e.target.value }))} />
                </label>
              ))}
              <button className="arena-accept" onClick={runAiNegotiation} disabled={running}>
                {running ? "Negotiating..." : "Run AI Negotiation"}
              </button>
              {error && <p role="alert">{error}</p>}
            </div>
          )}

          {/* Offer Management */}
          {mode === "human" && <div className="arena-side-card">
            <h3>
              <Target size={18} />
              Offer Management
            </h3>

            <label>Proposed salary / value (₹)</label>

            <input
              type="number"
              value={offer}
              onChange={(e) => setOffer(e.target.value)}
              min="0"
              disabled={status !== "Negotiation in progress"}
            />

            <p>
              Current offer: ₹
              {Number(offer).toLocaleString("en-IN")}
            </p>
          </div>}

          {/* Actions */}
          <div className="arena-side-card">
            <h3>Negotiation Actions</h3>

            {mode === "human" && <button
              className="arena-accept"
              onClick={acceptAgreement}
              disabled={status !== "Negotiation in progress"}
            >
              <Handshake size={17} />
              Accept Agreement
            </button>}

            <button
              className="arena-reset"
              onClick={reset}
              disabled={running}
            >
              <RotateCcw size={17} />
              Restart
            </button>

            <button
              className="arena-results"
              onClick={() => navigate("/results")}
              disabled={mode === "ai" && !["AGREEMENT_REACHED", "NEGOTIATION_FAILED", "MAX_ROUNDS_REACHED"].includes(status)}
            >
              View Results
            </button>
          </div>

          {/* Progress */}
          <div className="arena-side-card">
            <h3>Session Progress</h3>

            <div className="arena-progress">
              <div style={{ width: `${progress}%` }} />
            </div>

            <p>
              {Math.min(round, maxRounds)} of {maxRounds} rounds
            </p>
          </div>

        </aside>
      </div>

      <p className="arena-disclaimer">
        {mode === "human"
          ? "Human vs AI is a local demo."
          : "AI negotiations use the backend's single-price model; Gemini may use a reported fallback."}
      </p>

    </div>
  );
}

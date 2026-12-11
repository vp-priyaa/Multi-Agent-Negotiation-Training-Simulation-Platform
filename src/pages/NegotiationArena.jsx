import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Send,
  Handshake,
  RotateCcw,
  Clock,
  Target,
  Trophy,
  Bot,
  Loader2,
} from "lucide-react";
import { runNegotiation, buildPayload } from "../api";
import TokenUsage from "../TokenUsage";

const FALLBACK_AGENTS = [
  { id: "f1", name: "Alex Morgan", personality: "Aggressive", minimum: "75000", maximum: "120000", communication: "Direct and assertive" },
  { id: "f2", name: "Sarah Chen", personality: "Collaborative", minimum: "50000", maximum: "85000", communication: "Friendly and cooperative" },
  { id: "f3", name: "James Wilson", personality: "Risk-Averse", minimum: "60000", maximum: "90000", communication: "Analytical and cautious" },
];

function loadAgents() {
  try {
    const saved = JSON.parse(localStorage.getItem("negotiation-agents") || "null");
    if (Array.isArray(saved) && saved.length >= 2) return saved;
  } catch {
    /* ignore */
  }
  return FALLBACK_AGENTS;
}

const WELCOME = {
  speaker: "AI Negotiator",
  text: "Welcome! Let's discuss a mutually beneficial agreement.",
  type: "ai",
};

export default function NegotiationArena() {
  const navigate = useNavigate();

  const [simulation] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem("active-negotiation-simulation"));
    } catch {
      return null;
    }
  });

  const [agents] = useState(loadAgents);
  const [buyerId, setBuyerId] = useState(String(agents[0].id));
  const [sellerId, setSellerId] = useState(String(agents[1].id));
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [aiRun, setAiRun] = useState(false);
  const [usage, setUsage] = useState(null);

  const [round, setRound] = useState(1);
  const [offer, setOffer] = useState(50000);
  const [message, setMessage] = useState("");
  const [history, setHistory] = useState([WELCOME]);
  const [status, setStatus] = useState("Negotiation in progress");

  const [maxRoundsState, setMaxRoundsState] = useState(simulation?.rounds || 5);
  const maxRounds = maxRoundsState;
  const scenario = simulation?.scenario || "Salary Negotiation";
  const mode = simulation?.mode || "human";

  const inProgress = status === "Negotiation in progress";

  const sendMessage = () => {
    if (!message.trim() || !inProgress) return;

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
      if (next > maxRounds) setStatus("Maximum rounds reached");
      return next;
    });
  };

  const acceptAgreement = () => {
    if (!inProgress) return;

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

    sessionStorage.setItem("negotiation-result", JSON.stringify(finalResult));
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

  const runAiNegotiation = async () => {
    setError("");

    const buyerAgent = agents.find((a) => String(a.id) === buyerId);
    const sellerAgent = agents.find((a) => String(a.id) === sellerId);

    if (!buyerAgent || !sellerAgent || buyerId === sellerId) {
      setError("Choose two different agents, one as Buyer and one as Seller.");
      return;
    }

    const bMin = Number(buyerAgent.minimum);
    const bMax = Number(buyerAgent.maximum);
    const sMin = Number(sellerAgent.minimum);
    const sMax = Number(sellerAgent.maximum);

    if ([bMin, bMax, sMin, sMax].some((n) => !Number.isFinite(n) || n <= 0)) {
      setError("Both agents need numeric minimum and maximum values (see Agent Configuration).");
      return;
    }
    if (bMin > bMax || sMin > sMax) {
      setError("An agent's minimum value is higher than its maximum value.");
      return;
    }

    setRunning(true);
    setAiRun(true);
    setUsage(null);
    setStatus("Negotiation in progress");
    setHistory([
      {
        speaker: "System",
        text: "Buyer and Seller agents are negotiating. This can take up to a minute...",
        type: "system",
      },
    ]);

    try {
      const result = await runNegotiation(
        buildPayload({ scenario, buyerAgent, sellerAgent, maxRounds })
      );

      const turns = (result.history || []).map((turn) => ({
        speaker: `${turn.speaker === "buyer" ? "Buyer" : "Seller"} (${
          turn.speaker === "buyer" ? buyerAgent.name : sellerAgent.name
        })`,
        text:
          turn.offer != null
            ? `${turn.message} [Offer: ₹${Number(turn.offer).toLocaleString("en-IN")} | ${turn.action}]`
            : `${turn.message} [${turn.action}]`,
        type: turn.speaker === "buyer" ? "human" : "ai",
      }));

      const agreed = result.status === "AGREEMENT_REACHED";
      const finalOffer = result.final_offer ?? null;

      const summary = {
        speaker: "System",
        text: agreed
          ? `Agreement reached${finalOffer != null ? ` at ₹${Number(finalOffer).toLocaleString("en-IN")}` : ""}.`
          : `Negotiation ended: ${result.termination_reason || result.status}.`,
        type: "system",
      };

      const fullHistory = [...turns, summary];
      setHistory(fullHistory);
      setUsage(result.usage || null);
      setRound(result.current_round || turns.length);
      setMaxRoundsState(result.max_rounds || maxRounds);
      if (finalOffer != null) setOffer(finalOffer);
      setStatus(agreed ? "Agreement reached" : "Negotiation ended");

      // Score is a placeholder until the results page uses a real evaluation score.
      sessionStorage.setItem(
        "negotiation-result",
        JSON.stringify({
          scenario,
          outcome: agreed ? "Agreement reached" : "No agreement",
          score: agreed ? 85 : 40,
          rounds: result.current_round || turns.length,
          mode: "ai",
          completedAt: new Date().toISOString(),
          finalOffer: finalOffer != null ? Number(finalOffer) : null,
          conversation: fullHistory,
          usage: result.usage || null,
          demo: false,
        })
      );
    } catch (err) {
      setError(
        /503|high demand|UNAVAILABLE/i.test(err.message)
          ? "Gemini is busy right now. Wait a few minutes and try again."
          : err.message || "Could not reach the backend. Is it running on port 8000?"
      );
      setHistory([WELCOME]);
      setAiRun(false);
    } finally {
      setRunning(false);
    }
  };

  const reset = () => {
    setRound(1);
    setOffer(50000);
    setMessage("");
    setError("");
    setAiRun(false);
    setUsage(null);
    setStatus("Negotiation in progress");
    setMaxRoundsState(simulation?.rounds || 5);
    setHistory([WELCOME]);
    sessionStorage.removeItem("negotiation-result");
  };

  const progress = Math.min(100, (Math.min(round, maxRounds) / maxRounds) * 100);

  return (
    <div className="arena-page">
      <header className="arena-header">
        <div>
          <span className="eyebrow">LIVE TRAINING WORKSPACE</span>
          <h1 className="page-title-with-emoji">
            <span className="page-title-emoji" aria-hidden="true">🤝</span>Negotiation Arena
          </h1>
          <p>Practice negotiation and explore strategic decisions.</p>
        </div>
        <span className="arena-demo">{aiRun ? "GEMINI AI vs AI" : "MOCK SIMULATION"}</span>
      </header>

      <div className="arena-overview">
        <div>
          <span>Scenario</span>
          <strong>{scenario}</strong>
        </div>
        <div>
          <span>Mode</span>
          <strong>{aiRun ? "AI vs AI (Gemini)" : mode === "human" ? "Human vs AI" : "AI vs AI demo"}</strong>
        </div>
        <div>
          <span>Round</span>
          <strong>{Math.min(round, maxRounds)} / {maxRounds}</strong>
        </div>
        <div>
          <span>Status</span>
          <strong>{status}</strong>
        </div>
      </div>

      <div className="arena-layout">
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
              <div className={`arena-message ${item.type}`} key={index}>
                <strong>{item.speaker}</strong>
                <p>{item.text}</p>
              </div>
            ))}
          </div>

          {inProgress && !aiRun && (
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
              <button onClick={sendMessage} disabled={!message.trim()}>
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

          {status === "Negotiation ended" && (
            <div className="arena-warning">
              The negotiation ended without an agreement. Restart to try different agents.
            </div>
          )}

          {aiRun && !running && <TokenUsage usage={usage} />}
        </section>

        <aside className="arena-sidebar">
          <div className="arena-side-card">
            <h3>
              <Bot size={18} />
              AI vs AI (Gemini)
            </h3>

            <label>Buyer agent</label>
            <select value={buyerId} onChange={(e) => setBuyerId(e.target.value)} disabled={running}>
              {agents.map((a) => (
                <option key={a.id} value={String(a.id)}>
                  {a.name} ({a.personality})
                </option>
              ))}
            </select>

            <label>Seller agent</label>
            <select value={sellerId} onChange={(e) => setSellerId(e.target.value)} disabled={running}>
              {agents.map((a) => (
                <option key={a.id} value={String(a.id)}>
                  {a.name} ({a.personality})
                </option>
              ))}
            </select>

            <button className="arena-accept" onClick={runAiNegotiation} disabled={running}>
              {running ? <Loader2 size={17} className="spin" /> : <Bot size={17} />}
              {running ? "Negotiating..." : "Run AI Negotiation"}
            </button>

            {error && <p style={{ color: "#b42318", marginTop: 8 }}>{error}</p>}
          </div>

          <div className="arena-side-card">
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
              disabled={!inProgress || aiRun}
            />
            <p>Current offer: ₹{Number(offer).toLocaleString("en-IN")}</p>
          </div>

          <div className="arena-side-card">
            <h3>Negotiation Actions</h3>
            <button
              className="arena-accept"
              onClick={acceptAgreement}
              disabled={!inProgress || aiRun}
            >
              <Handshake size={17} />
              Accept Agreement
            </button>
            <button className="arena-reset" onClick={reset} disabled={running}>
              <RotateCcw size={17} />
              Restart
            </button>
            <button className="arena-results" onClick={() => navigate("/results")}>
              View Results
            </button>
          </div>

          <div className="arena-side-card">
            <h3>Session Progress</h3>
            <div className="arena-progress">
              <div style={{ width: `${progress}%` }} />
            </div>
            <p>{Math.min(round, maxRounds)} of {maxRounds} rounds</p>
          </div>
        </aside>
      </div>

      <p className="arena-disclaimer">
        Human vs AI chat is still simulated locally. The AI vs AI card uses the real Gemini backend.
      </p>
    </div>
  );
}
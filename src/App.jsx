import React, { useMemo, useRef, useState } from "react";
import {
  GraduationCap, Home, FileText, Layers, ClipboardCheck, MessageCircle,
  Moon, Sun, Youtube, FileUp, Clipboard, CloudUpload, Sparkles, Download,
  ArrowRight, ChevronLeft, ChevronRight, Eye, EyeOff, Send, Bot, User,
  CheckCircle2, Circle, Menu, X, BookOpen, Lightbulb, LoaderCircle,
  Trash2, PlayCircle, PanelLeftClose
} from "lucide-react";

import { isValidYouTubeInput, notesToContext } from "./utils.js";

const API_URL = (
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "")
).replace(/\/+$/, "");

const sampleNotes = {
  title: "Eigenvalues and Eigenvectors",
  sections: [
    { heading: "1. Introduction", body: "Eigenvalues and eigenvectors are important concepts in linear algebra. They help explain how a matrix transformation changes a vector." },
    { heading: "2. Eigenvalues", body: "An eigenvalue is a scalar value that describes how a transformation scales an eigenvector." },
    { heading: "3. Eigenvectors", body: "An eigenvector is a non-zero vector whose direction remains unchanged under a linear transformation." },
    { heading: "4. Important Formula", body: "Av = λv", detail: "A = square matrix  •  v = eigenvector  •  λ = eigenvalue" }
  ]
};

const sampleCards = [
  ["What is an eigenvalue?", "A scalar that tells how much an eigenvector is scaled by a transformation."],
  ["What is an eigenvector?", "A non-zero vector whose direction stays unchanged after a matrix transformation."],
  ["What is the eigenvalue equation?", "Av = λv"],
  ["What does A represent in Av = λv?", "A represents a square matrix."],
  ["Can an eigenvector be the zero vector?", "No. An eigenvector must be non-zero."]
];

const sampleQuestions = [
  { q: "What does an eigenvector represent?", options: ["A vector whose direction remains unchanged", "A matrix determinant", "A scalar value", "A matrix inverse"], answer: 0, why: "An eigenvector keeps the same direction under the transformation; its magnitude may change." },
  { q: "Which equation defines eigenvalues and eigenvectors?", options: ["A + v = λ", "Av = λv", "A = v + λ", "Av = 0"], answer: 1, why: "The defining relationship is Av = λv, where λ is the eigenvalue and v is the eigenvector." },
  { q: "An eigenvector must be:", options: ["A zero vector", "A non-zero vector", "A scalar only", "A rectangular matrix"], answer: 1, why: "By definition, an eigenvector is non-zero." }
];

const navItems = [
  ["home", "Home", Home], ["notes", "Notes", FileText], ["flashcards", "Flashcards", Layers],
  ["quiz", "Quiz", ClipboardCheck], ["chat", "Chat", MessageCircle]
];

function App() {
  const [screen, setScreen] = useState("home");
  const [dark, setDark] = useState(false);
  const [mobileNav, setMobileNav] = useState(false);
  const [sourceTab, setSourceTab] = useState("youtube");
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [pastedText, setPastedText] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [materialText, setMaterialText] = useState("");
  const [materialName, setMaterialName] = useState("");
  const [notes, setNotes] = useState(sampleNotes);
  const [cards, setCards] = useState(sampleCards);
  const [cardIndex, setCardIndex] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [quizQuestions, setQuizQuestions] = useState(sampleQuestions);
  const [selectedAnswer, setSelectedAnswer] = useState(null);
  const [quizSubmitted, setQuizSubmitted] = useState(false);
  const [quizScore, setQuizScore] = useState(0);
  const [quizFinished, setQuizFinished] = useState(false);
  const [isDemoNotes, setIsDemoNotes] = useState(true);
  const [messages, setMessages] = useState([
    { role: "assistant", text: "Hi! I'm your StudyMate AI assistant. Ask me anything about your study material. Try: “Explain eigenvalues in simple English.”" }
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("Ready! Upload your study material to generate AI notes, flashcards and quizzes.");
  const fileInput = useRef(null);
  const noticeTimer = useRef(null);
  const totalQuestions = quizQuestions.length || 1;
  const currentQuestion = quizQuestions[questionIndex % totalQuestions];
  const progress = useMemo(() => ((questionIndex + 1) / totalQuestions) * 100, [questionIndex, totalQuestions]);

  function showNotice(text) {
    setNotice(text);
    if (noticeTimer.current) window.clearTimeout(noticeTimer.current);
    noticeTimer.current = window.setTimeout(() => setNotice(""), 6500);
  }

  async function readErrorDetail(res, fallback) {
    const data = await res.json().catch(() => ({}));
    if (typeof data.detail === "string" && data.detail.trim()) return data.detail;
    if (Array.isArray(data.detail) && data.detail.length) {
      return data.detail.map(item => item.msg || JSON.stringify(item)).join("; ");
    }
    return fallback;
  }

  async function generateFromText(text, name = "Study material") {
    const clean = text.trim();
    if (!clean) {
      showNotice("Please add a YouTube link, upload a document, or paste some study content first.");
      return;
    }
    setMaterialText(clean);
    setMaterialName(name);
    setBusy(true);
    try {
      let response;
      try {
        response = await fetch(`${API_URL}/api/generate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: clean, source_name: name })
        });
      } catch {
        throw new Error(`Can't reach the backend at ${API_URL}. Showing preview mode.`);
      }
      if (!response.ok) {
        const detail = await readErrorDetail(response, "Could not generate AI study materials.");
        throw new Error(detail);
      }
      const data = await response.json();
      if (data.notes?.sections?.length) {
        setNotes(data.notes);
        setIsDemoNotes(false);
      }
      if (data.flashcards?.length) {
        setCards(data.flashcards.map(c => [c.question, c.answer]));
        setCardIndex(0);
        setShowAnswer(false);
      }
      if (data.quiz?.length) {
        setQuizQuestions(data.quiz.map(q => ({
          q: q.question,
          options: q.options,
          answer: q.answer_index,
          why: q.explanation
        })));
        setQuestionIndex(0);
        setQuizScore(0);
        setSelectedAnswer(null);
        setQuizSubmitted(false);
        setQuizFinished(false);
      }
      showNotice("Study materials generated from your content!");
    } catch (err) {
      setIsDemoNotes(true);
      setNotes({
        title: name,
        sections: [
          { heading: "Your study material is ready", body: clean.slice(0, 850) + (clean.length > 850 ? "…" : "") },
          { heading: "Next step", body: err.message || "Connect the FastAPI backend and add your Gemini API key to generate structured AI notes, flashcards and quizzes." }
        ]
      });
      showNotice(err.message || "Showing your content in demo mode. Start the backend and configure Gemini for AI generation.");
    } finally {
      setBusy(false);
      setScreen("notes");
    }
  }

  async function processYouTube() {
    if (!youtubeUrl.trim()) return showNotice("Paste a YouTube lecture URL first.");
    if (!isValidYouTubeInput(youtubeUrl)) {
      return showNotice("That doesn't look like a valid YouTube URL. Please check the link.");
    }
    setBusy(true);
    try {
      let res;
      try {
        res = await fetch(`${API_URL}/api/youtube/transcript`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: youtubeUrl.trim() })
        });
      } catch {
        throw new Error(`Can't reach the backend at ${API_URL}. Start it with: cd backend && uvicorn server:app --reload --port 8000`);
      }
      if (!res.ok) {
        const detail = await readErrorDetail(res, "Could not fetch the transcript for this video.");
        throw new Error(detail);
      }
      const data = await res.json();
      await generateFromText(data.transcript, data.title || "YouTube lecture");
    } catch (err) {
      setBusy(false);
      showNotice(err.message || "Could not process this video. You can still use Paste Text or a document.");
    }
  }

  async function handleFile(file) {
    if (!file) return;
    const allowed = [".pdf", ".ppt", ".pptx", ".docx", ".txt"];
    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!allowed.includes(ext)) return showNotice("Supported formats: PDF, PPT, PPTX, DOCX and TXT.");
    if (file.size > 15 * 1024 * 1024) return showNotice("File is larger than 15 MB.");
    setSelectedFile(file);
    setMaterialName(file.name);
    // Browser can read plain text directly. Office/PDF extraction is handled by the backend.
    if (ext === ".txt") {
      const text = await file.text();
      setMaterialText(text);
    } else {
      setMaterialText("");
    }
    setScreen("upload");
    showNotice(`${file.name} selected. Click Generate Study Material to process it.`);
  }

  async function processFile() {
    if (!selectedFile) {
      return showNotice("Choose a document first.");
    }
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", selectedFile);

      let res;
      try {
        res = await fetch(`${API_URL}/api/upload`, {
          method: "POST",
          body: form
        });
      } catch {
        throw new Error(`Can't reach the backend at ${API_URL}. Start it with: cd backend && uvicorn server:app --reload --port 8000`);
      }

      if (!res.ok) {
        const detail = await readErrorDetail(res, "Document upload failed.");
        throw new Error(detail);
      }

      const data = await res.json();
      if (!data.text || !data.text.trim()) {
        throw new Error("Document uploaded, but no text was extracted.");
      }

      await generateFromText(data.text, selectedFile.name);
    } catch (error) {
      showNotice(error.message || "Document processing failed.");
    } finally {
      setBusy(false);
    }
  }

  async function sendChat() {
    const question = chatInput.trim();
    if (!question || chatBusy) return;
    setMessages(prev => [...prev, { role: "user", text: question }]);
    setChatInput("");
    setChatBusy(true);
    const context = materialText.trim() || notesToContext(notes);
    try {
      let res;
      try {
        res = await fetch(`${API_URL}/api/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, context })
        });
      } catch {
        throw new Error(`Can't reach the backend at ${API_URL}. Start the FastAPI server to enable AI Study Chat.`);
      }
      if (!res.ok) {
        const detail = await readErrorDetail(res, "AI Study Chat could not answer right now.");
        throw new Error(detail);
      }
      const data = await res.json();
      setMessages(prev => [...prev, { role: "assistant", text: data.answer || "I could not generate an answer." }]);
    } catch (err) {
      setMessages(prev => [...prev, { role: "assistant", text: err.message || "Unable to get an AI response right now." }]);
    } finally {
      setChatBusy(false);
    }
  }

  function submitQuiz() {
    if (selectedAnswer === null) return showNotice("Select an answer before submitting.");
    const correct = selectedAnswer === currentQuestion.answer;
    setQuizScore(s => s + (correct ? 1 : 0));
    setQuizSubmitted(true);
  }

  function nextQuestion() {
    if (questionIndex + 1 >= totalQuestions) {
      setQuizFinished(true);
      return;
    }
    setQuestionIndex(i => i + 1);
    setSelectedAnswer(null);
    setQuizSubmitted(false);
  }

  function restartQuiz() {
    setQuestionIndex(0);
    setQuizScore(0);
    setSelectedAnswer(null);
    setQuizSubmitted(false);
    setQuizFinished(false);
  }

  const pageTitle = {
    home: "Home", upload: "Document Upload", notes: "Smart Notes",
    flashcards: "Flashcards", quiz: "MCQ Quiz", chat: "AI Study Chat"
  }[screen];

  return (
    <div className={dark ? "app dark" : "app"}>
      <aside className={`sidebar ${mobileNav ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-icon"><GraduationCap size={25} /></div>
          <div><strong>StudyMate <span>AI</span></strong><small>Your learning companion</small></div>
          <button className="icon-btn close-nav" onClick={() => setMobileNav(false)} aria-label="Close menu"><X /></button>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {navItems.map(([id, label, Icon]) => (
            <button key={id} className={`nav-item ${screen === id || (id === "home" && screen === "upload") ? "active" : ""}`} onClick={() => { setScreen(id); setMobileNav(false); }}>
              <Icon size={18} /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="online-dot"></div><span>System online</span>
          <button className="theme-toggle" onClick={() => setDark(!dark)}>{dark ? <Sun size={17}/> : <Moon size={17}/>} {dark ? "Light mode" : "Dark mode"}</button>
        </div>
      </aside>

      {mobileNav && <button className="scrim" onClick={() => setMobileNav(false)} aria-label="Close navigation" />}
      <main className="main">
        <header className="topbar">
          <button className="icon-btn mobile-menu" onClick={() => setMobileNav(true)} aria-label="Open menu"><Menu /></button>
          <div className="breadcrumb">Workspace <span>/</span> {pageTitle}</div>
          <div className="top-right"><span className="status-pill"><i></i> Online</span><div className="avatar">S</div></div>
        </header>

        {notice && <div className="notice"><Lightbulb size={16}/><span>{notice}</span><button onClick={() => setNotice("")}><X size={15}/></button></div>}

        {screen === "home" && (
          <section className="content">
            <div className="welcome">
              <div><div className="eyebrow">YOUR PERSONAL LEARNING SPACE</div><h1>Good evening! <span className="wave">👋</span></h1><p>What would you like to study today?</p></div>
              <div className="welcome-art"><BookOpen size={48}/><GraduationCap size={38}/><Sparkles size={18}/></div>
            </div>
            <div className="panel create-panel">
              <div className="panel-heading"><div><h2>Create new study session</h2><p>Choose how you want to add your learning material.</p></div><span className="step-tag">STEP 01</span></div>
              <div className="source-tabs">
                <button className={sourceTab === "youtube" ? "source-tab selected" : "source-tab"} onClick={() => setSourceTab("youtube")}><Youtube className="youtube-icon"/> YouTube</button>
                <button className={sourceTab === "documents" ? "source-tab selected" : "source-tab"} onClick={() => setSourceTab("documents")}><FileText/> Documents</button>
                <button className={sourceTab === "text" ? "source-tab selected" : "source-tab"} onClick={() => setSourceTab("text")}><Clipboard/> Paste text</button>
              </div>
              {sourceTab === "youtube" && <div className="source-form">
                <label htmlFor="youtube">Paste YouTube lecture URL</label>
                <div className="input-action"><input id="youtube" value={youtubeUrl} onChange={e => setYoutubeUrl(e.target.value)} placeholder="https://www.youtube.com/watch?v=..." /><button className="primary-btn" onClick={processYouTube} disabled={busy}>{busy ? <LoaderCircle className="spin"/> : <PlayCircle size={17}/>} Process Video</button></div>
                <div className="helper"><CheckCircle2 size={14}/> Available captions/transcripts will be processed.</div>
              </div>}
              {sourceTab === "documents" && <div className="source-form">
                <label>Upload your educational document</label>
                <button className="dropzone compact-drop" onClick={() => fileInput.current?.click()}><CloudUpload size={28}/><strong>{selectedFile ? selectedFile.name : "Choose a file from your computer"}</strong><span>PDF · PPT · PPTX · DOCX · TXT</span></button>
                <input ref={fileInput} hidden type="file" accept=".pdf,.ppt,.pptx,.docx,.txt" onChange={e => handleFile(e.target.files?.[0])}/>
                {selectedFile && <button className="primary-btn full-btn" onClick={processFile} disabled={busy}>{busy ? "Processing…" : "Generate Study Material"}</button>}
              </div>}
              {sourceTab === "text" && <div className="source-form">
                <label htmlFor="studytext">Paste your study content</label>
                <textarea id="studytext" className="text-area" rows="5" value={pastedText} onChange={e => setPastedText(e.target.value)} placeholder="Paste your textbook content, lecture notes or educational text here…"/>
                <button className="primary-btn full-btn" onClick={() => generateFromText(pastedText, "Pasted study content")} disabled={busy}>{busy ? "Processing…" : <><Sparkles size={16}/> Generate Study Materials</>}</button>
              </div>}
            </div>
            <div className="section-heading"><div><h2>Your AI learning tools</h2><p>Everything you need to learn and revise.</p></div></div>
            <div className="tool-grid">
              <button className="tool-card blue" onClick={() => setScreen("notes")}><div className="tool-icon"><FileText/></div><strong>Smart Notes</strong><span>Generate summaries</span><ArrowRight className="tool-arrow"/></button>
              <button className="tool-card green" onClick={() => setScreen("flashcards")}><div className="tool-icon"><Layers/></div><strong>Flashcards</strong><span>Remember concepts</span><ArrowRight className="tool-arrow"/></button>
              <button className="tool-card purple" onClick={() => setScreen("quiz")}><div className="tool-icon"><ClipboardCheck/></div><strong>MCQ Quiz</strong><span>Test your knowledge</span><ArrowRight className="tool-arrow"/></button>
              <button className="tool-card orange" onClick={() => setScreen("chat")}><div className="tool-icon"><MessageCircle/></div><strong>AI Study Chat</strong><span>Ask your questions</span><ArrowRight className="tool-arrow"/></button>
            </div>
          </section>
        )}

        {screen === "upload" && (
          <section className="content narrow">
            <div className="page-intro"><div className="eyebrow">ADD LEARNING MATERIAL</div><h1>Upload Study Material</h1><p>Upload your educational documents to create personalised study resources.</p></div>
            <div className="panel upload-panel">
              <button className="dropzone large-drop" onClick={() => fileInput.current?.click()}><div className="upload-cloud"><CloudUpload size={34}/></div><strong>Drag & Drop Your Files</strong><span>Or <u>browse files</u> from your computer</span><small>PDF · PPT · PPTX · DOCX · TXT</small><b className="choose-btn">Choose Files</b></button>
              <input ref={fileInput} hidden type="file" accept=".pdf,.ppt,.pptx,.docx,.txt" onChange={e => handleFile(e.target.files?.[0])}/>
              {selectedFile && <div className="file-row"><div className="pdf-icon"><FileText/></div><div className="file-info"><strong>{selectedFile.name}</strong><span>Document selected and ready for processing</span></div><button className="icon-btn" onClick={() => setSelectedFile(null)}><Trash2 size={17}/></button></div>}
              <button className="primary-btn full-btn" disabled={!selectedFile || busy} onClick={processFile}>{busy ? <><LoaderCircle className="spin"/> Processing…</> : <><Sparkles size={17}/> Generate Study Material</>}</button>
            </div>
          </section>
        )}

        {screen === "notes" && (
          <section className="content">
            <div className="page-title-row"><div><div className="eyebrow">YOUR LEARNING SUMMARY</div><h1>Smart Notes</h1><p>Structured, easy-to-understand notes from your material.</p></div><div className="row-actions"><span className="example-tag">{isDemoNotes ? "EXAMPLE / DEMO" : "AI GENERATED"}</span><button className="secondary-btn" onClick={() => window.print()}><Download size={16}/> Download</button><button className="primary-btn" onClick={() => setScreen("flashcards")}>Make Flashcards <ArrowRight size={16}/></button></div></div>
            <div className="notes-layout"><article className="panel notes-paper"><div className="notes-kicker">STUDYMATE AI • STUDY NOTES</div><h2>{notes.title}</h2>{notes.sections.map((s,i) => <div className="note-section" key={i}><h3>{s.heading}</h3><p className={s.heading.includes("Formula") ? "formula" : ""}>{s.body}</p>{s.detail && <p className="formula-detail">{s.detail}</p>}</div>)}<div className="notes-footer">Generated for learning and revision • Review formulas with your course material.</div></article><aside className="panel notes-aside"><div className="aside-illustration"><BookOpen size={58}/><Sparkles size={20}/></div><h3>Make learning stick</h3><p>Turn these notes into quick revision cards or test your understanding with a quiz.</p><button className="primary-btn full-btn" onClick={() => setScreen("flashcards")}>Make Flashcards <ArrowRight size={16}/></button><button className="secondary-btn full-btn" onClick={() => setScreen("quiz")}>Take a Quiz</button></aside></div>
          </section>
        )}

        {screen === "flashcards" && (
          <section className="content narrow">
            <div className="page-intro centered"><div className="eyebrow">ACTIVE RECALL</div><h1>Flashcard Revision</h1><p>Think about your answer, then reveal it.</p></div>
            <div className="flash-progress"><span>Card {cardIndex + 1} of {cards.length}</span><div><i style={{width: `${((cardIndex + 1) / cards.length) * 100}%`}}/></div></div>
            <button className={`flashcard ${showAnswer ? "revealed" : ""}`} onClick={() => setShowAnswer(!showAnswer)}>
              <span className="question-label">{showAnswer ? "ANSWER" : "QUESTION"}</span>
              <strong>{showAnswer ? cards[cardIndex]?.[1] : cards[cardIndex]?.[0]}</strong>
              <span className="reveal-hint">{showAnswer ? "Tap to see the question again" : "Think about your answer, then reveal it."}</span>
              <span className="reveal-button">{showAnswer ? <><EyeOff size={17}/> Hide Answer</> : <><Eye size={17}/> Reveal Answer</>}</span>
            </button>
            <div className="flash-actions"><button className="secondary-btn" onClick={() => {setCardIndex(i => (i - 1 + cards.length) % cards.length);setShowAnswer(false);}}><ChevronLeft size={17}/> Previous</button><button className="primary-btn" onClick={() => {setCardIndex(i => (i + 1) % cards.length);setShowAnswer(false);}}>Next <ChevronRight size={17}/></button></div>
          </section>
        )}

        {screen === "quiz" && (
          <section className="content narrow">
            <div className="page-intro"><div className="eyebrow">CHECK YOUR UNDERSTANDING</div><h1>Test your knowledge</h1><p>Choose the best answer for each question.</p></div>
            {quizFinished ? (
              <div className="panel quiz-panel">
                <h2>Quiz complete!</h2>
                <p>You scored <strong>{quizScore}</strong> out of <strong>{totalQuestions}</strong>.</p>
                <div className="quiz-bottom"><button className="primary-btn" onClick={restartQuiz}>Restart Quiz <ArrowRight size={16}/></button></div>
              </div>
            ) : (
              <>
                <div className="quiz-meta"><strong>Question {questionIndex + 1} of {totalQuestions}</strong><div className="quiz-track"><i style={{width: `${progress}%`}}/></div><span>Score: {quizScore}</span></div>
                <div className="panel quiz-panel"><h2>{currentQuestion.q}</h2><div className="answer-list">{currentQuestion.options.map((opt,i) => <button key={i} disabled={quizSubmitted} className={`answer-option ${selectedAnswer === i ? "chosen" : ""} ${quizSubmitted && i === currentQuestion.answer ? "correct" : ""} ${quizSubmitted && selectedAnswer === i && i !== currentQuestion.answer ? "incorrect" : ""}`} onClick={() => setSelectedAnswer(i)}><span className="option-letter">{String.fromCharCode(65+i)}</span>{opt}{quizSubmitted && i === currentQuestion.answer && <CheckCircle2 className="answer-check"/>}</button>)}</div>
                  {quizSubmitted && <div className={`explanation ${selectedAnswer === currentQuestion.answer ? "good" : "bad"}`}><strong>{selectedAnswer === currentQuestion.answer ? "Correct answer!" : "Not quite — here's why."}</strong><p>{currentQuestion.why}</p></div>}
                  <div className="quiz-bottom">{quizSubmitted ? <button className="primary-btn" onClick={nextQuestion}>{questionIndex + 1 >= totalQuestions ? "Finish Quiz" : "Next Question"} <ArrowRight size={16}/></button> : <button className="primary-btn" onClick={submitQuiz}>Submit Answer</button>}</div>
                </div>
              </>
            )}
          </section>
        )}

        {screen === "chat" && (
          <section className="content chat-content">
            <div className="page-intro"><div className="eyebrow">YOUR PERSONAL AI TUTOR</div><h1>AI Study Chat</h1><p>Ask questions based on your uploaded material.</p></div>
            <div className="panel chat-panel">
              <div className="chat-header"><div className="bot-avatar"><Bot/></div><div><strong>StudyMate AI Assistant</strong><span><i/> {chatBusy ? "Thinking…" : "Ready to help you learn"}</span></div><span className="context-chip">{materialName || "Sample study context"}</span></div>
              <div className="chat-messages">
                {messages.map((m,i) => <div className={`message ${m.role}`} key={i}><div className="message-avatar">{m.role === "assistant" ? <Bot size={17}/> : <User size={17}/>}</div><div className="bubble"><small>{m.role === "assistant" ? "StudyMate AI" : "You"}</small><p>{m.text}</p></div></div>)}
              </div>
              <form className="chat-compose" onSubmit={e => {e.preventDefault();sendChat();}}><input value={chatInput} onChange={e => setChatInput(e.target.value)} disabled={chatBusy} placeholder="Type your question here…"/><button className="primary-btn send-btn" disabled={chatBusy} aria-label="Send message">{chatBusy ? <LoaderCircle className="spin" size={18}/> : <Send size={18}/>}</button></form>
              <div className="chat-footnote">AI answers should be checked against your class notes and trusted learning resources.</div>
            </div>
          </section>
        )}

        <footer className="footer"><span>© 2026 StudyMate AI</span><span>Learn smarter, not harder <Sparkles size={13}/></span></footer>
      </main>
    </div>
  );
}

export default App;

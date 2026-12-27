import { useEffect, useRef, useState } from 'react'

// Questions the assistant is known to understand.
const SUGGESTIONS = [
  'Which products generated the most revenue this quarter?',
  'What was the total revenue last month?',
  'How many orders were there in 2011?',
  'What is average order value?',
  'What can I do about slow-moving products?',
]

function AssistantChat() {
  const [open, setOpen] = useState(false)
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [waiting, setWaiting] = useState(false)
  const endRef = useRef(null)

  // Keeps the newest message in view.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'nearest' })
  }, [messages, waiting, open])

  function ask(text) {
    const clean = text.trim()
    if (!clean || waiting) return
    setMessages((old) => [...old, { from: 'you', text: clean }])
    setQuestion('')
    setWaiting(true)

    fetch('/assistant', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: clean }),
    })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((body) => setMessages((old) => [
        ...old, { from: 'bot', text: body.answer, sources: body.sources },
      ]))
      .catch(() => setMessages((old) => [
        ...old, { from: 'bot', text: 'Sorry, I could not answer that. Check that the backend and API key are set up.' },
      ]))
      .finally(() => setWaiting(false))
  }

  if (!open) {
    return (
      <button type="button" className="chat-bubble" onClick={() => setOpen(true)}>
        💬 Ask StockPulse
      </button>
    )
  }

  return (
    <aside className="chat fade-in" aria-label="Retail assistant">
      <header>
        <strong>🤖 Retail assistant</strong>
        <button type="button" aria-label="Close assistant" onClick={() => setOpen(false)}>✕</button>
      </header>

      <div className="chat-messages" aria-live="polite">
        <p className="chat-note">
          Data questions use the whole dataset or a period you name, not the dashboard filter.
          "This quarter" means the latest quarter in the data.
        </p>
        {messages.length === 0 && SUGGESTIONS.map((text) => (
          <button type="button" className="chip" key={text} onClick={() => ask(text)}>{text}</button>
        ))}
        {messages.map((message, index) => (
          <div key={index} className={`message ${message.from}`}>
            {message.text}
            {message.sources?.length > 0 && (
              <small>Source: {message.sources.join(', ')}</small>
            )}
          </div>
        ))}
        {waiting && <div className="message bot">Thinking…</div>}
        <div ref={endRef} />
      </div>

      <div className="chat-input">
        <input type="text" value={question} maxLength={300} placeholder="Type a question"
          aria-label="Your question"
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => event.key === 'Enter' && ask(question)} />
        <button type="button" onClick={() => ask(question)} disabled={waiting}>Send</button>
      </div>
    </aside>
  )
}

export default AssistantChat
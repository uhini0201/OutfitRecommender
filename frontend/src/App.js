import React, { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import axios from "axios";
import "./App.css"; // Keep for global styling like scrollbars

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL

export default function App() {
  const [messages, setMessages] = useState([
    { sender: "bot", text: "👋 How can I help you with your outfit today?" }
  ]);
  const [input, setInput] = useState("");
  const [image, setImage] = useState(null);
  const fileInputRef = useRef();
  const chatEndRef = useRef();
  const [lightboxImages, setLightboxImages] = useState([]);
  const [currentImageIndex, setCurrentImageIndex] = useState(0);

  const [isSendHover, setSendHover] = useState(false);
  const [isFileHover, setFileHover] = useState(false);
  const [isInputFocus, setInputFocus] = useState(false);
  const [isChatHover, setChatHover] = useState(false);

  const [basicIdea, setBasicIdea] = useState(null);
  const [pendingRec, setPendingRec] = useState(null); // 👈 store hidden rec until user says yes

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    axios
      .post(`${BACKEND_URL}/api/reset_session/`, {}, { withCredentials: true })
      .then(res => console.log("Session reset:", res.data))
      .catch(err => console.error(err));
  }, []);

  function BasicIdeaCard({ idea }) {
    return (
      <div style={styles.basicIdeaCard}>
        <h3 style={{ margin: 0, color: "#1976d2" }}>💡 Basic Idea</h3>
        <p style={{ marginTop: "6px", fontSize: "14px", lineHeight: "1.5" }}>
          {idea}
        </p>
      </div>
    );
  }

  const sendMessage = async () => {
    if (!input && !image) return;

    setMessages(prev => {
      const newMsgs = [...prev];
      if (input) newMsgs.push({ sender: "user", text: input });
      if (image) newMsgs.push({ sender: "user", image: URL.createObjectURL(image) });
      return newMsgs;
    });

    const formData = new FormData();
    if (input) formData.append("message", input);
    if (image) formData.append("image", image);

    try {
      const res = await axios.post(
        `${BACKEND_URL}/api/chat_recommend/`,
        formData,
        { headers: { "Content-Type": "multipart/form-data" }, withCredentials: true }
      );


      const { reply, recommendation, basic_idea, follow_up } = res.data;

      if (basic_idea) setBasicIdea(basic_idea);

      // ✅ Hold recommendation until user confirms
      if (recommendation) setPendingRec(recommendation);

      // Always show bot's conversational reply
      setMessages(prev => [...prev, { sender: "bot", text: reply }]);

      if (follow_up) {
        setMessages(prev => [...prev, { sender: "bot", text: follow_up }]);
      }
    } catch {
      setMessages(prev => [
        ...prev,
        { sender: "bot", text: "⚠️ Oops, something went wrong!" }
      ]);
    }

    setInput("");
    setImage(null);
    fileInputRef.current.value = null;
  };

  // 👇 Reveal recommendation if user says yes
  useEffect(() => {
    if (!pendingRec) return;

    const lastMsg = messages[messages.length - 1];
    if (lastMsg?.sender === "user") {
        const rec = pendingRec;
        const styledText = `
          Here’s how I’d style your **${rec.item}**:

- Start with the **${rec.item}** as your base.  
- Pair it with **${rec.pair_with.join(", ")}** to build the look.  
- For footwear, I’d recommend **${rec.footwear || "a versatile option"}**.  
- Accessorize with **${(rec.accessories || []).join(", ") || "minimal pieces"}**.  
- For hairstyle, go with **${rec.hairstyle || "something sleek and modern"}**.  

📝 ${rec.notes || ""}
            `;
        setMessages(prev => [
          ...prev,
          { sender: "bot", text: "✨ Here’s your full recommendation:" },
          { sender: "bot", text: styledText,isMarkdown: true }
        ]);
        if (rec.image_examples?.length > 0) {
          setMessages(prev => [...prev, { sender: "bot", image: rec.image_examples[0] }]);
        }
        if (rec.pinterest_search_url) {
          setMessages(prev => [
            ...prev,
            { sender: "bot", text: "🔍 See more ideas on Pinterest", link: rec.pinterest_search_url }
          ]);
        }
        setPendingRec(null); // clear once shown
    }
  }, [messages, pendingRec]);

  const handleKeyPress = e => {
    if (e.key === "Enter") {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div style={styles.container}>
      <div style={styles.chatWrapper}>
        <div
          className="chat-box"
          style={{
            ...styles.chatBox,
            ...(isChatHover ? styles.chatBoxHover : {})
          }}
          onMouseEnter={() => setChatHover(true)}
          onMouseLeave={() => setChatHover(false)}
        >
          {messages.map((msg, i) => (
            <div
              key={i}
              style={{
                ...styles.message,
                alignSelf: msg.sender === "user" ? "flex-end" : "flex-start",
                backgroundColor: msg.sender === "user" ? "#d1e7ff" : "#f5f5f5",
                borderBottomLeftRadius: msg.sender === "user" ? "12px" : "4px",
                borderBottomRightRadius: msg.sender === "user" ? "4px" : "12px"
              }}
            >
              {msg.text && !msg.link && (
                <ReactMarkdown
                  components={{
                    strong: ({ node, ...props }) => (
                      <strong style={{ color: "#d32f2f" }} {...props} />
                    ),
                    h2: ({ node, ...props }) => (
                      <h2 style={{ marginTop: "10px", color: "#1976d2" }} {...props} />
                    ),
                    li: ({ node, ...props }) => (
                      <li style={{ marginBottom: "4px" }} {...props} />
                    )
                  }}
                >
                  {msg.text}
                </ReactMarkdown>
              )}

              {msg.image && (
                <img
                  src={msg.image}
                  alt="outfit"
                  style={styles.chatImage}
                  onClick={() => {
                    const allImages = messages.filter(m => m.image).map(m => m.image);
                    const clickedIndex = allImages.indexOf(msg.image);
                    setLightboxImages(allImages);
                    setCurrentImageIndex(clickedIndex);
                  }}
                />
              )}
              {msg.link && (
                <a
                  href={msg.link}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={styles.link}
                >
                  {msg.text}
                </a>
              )}
            </div>
          ))}
          <div ref={chatEndRef} />
        </div>

        {/* ✅ Show basic idea separately */}
        {basicIdea && <BasicIdeaCard idea={basicIdea} />}

        {/* Lightbox */}
        {lightboxImages.length > 0 && (
          <div style={styles.lightbox}>
            <button onClick={() => setLightboxImages([])} style={styles.closeBtn}>
              ✕
            </button>
            <img
              src={lightboxImages[currentImageIndex]}
              alt="outfit enlarged"
              style={styles.lightboxImage}
            />
            <div style={styles.navBtns}>
              <button
                onClick={() =>
                  setCurrentImageIndex(
                    (currentImageIndex - 1 + lightboxImages.length) % lightboxImages.length
                  )
                }
                style={styles.navBtn}
              >
                ◀ Prev
              </button>
              <button
                onClick={() =>
                  setCurrentImageIndex((currentImageIndex + 1) % lightboxImages.length)
                }
                style={styles.navBtn}
              >
                Next ▶
              </button>
            </div>
          </div>
        )}

        {/* Input Row */}
        <div style={styles.inputRow}>
          <input
            type="text"
            value={input}
            onChange={e => setInput(e.target.value)}
            onFocus={() => setInputFocus(true)}
            onBlur={() => setInputFocus(false)}
            onKeyDown={handleKeyPress}
            placeholder="Type your message..."
            style={{
              ...styles.textInput,
              ...(isInputFocus ? styles.textInputFocus : {})
            }}
          />

          <label
            style={{
              ...styles.fileInputLabel,
              ...(isFileHover ? styles.fileInputLabelHover : {})
            }}
            onMouseEnter={() => setFileHover(true)}
            onMouseLeave={() => setFileHover(false)}
          >
            📎
            <input
              type="file"
              ref={fileInputRef}
              onChange={e => setImage(e.target.files[0])}
              style={styles.hiddenFileInput}
            />
          </label>

          <button
            onClick={sendMessage}
            onMouseEnter={() => setSendHover(true)}
            onMouseLeave={() => setSendHover(false)}
            style={{
              ...styles.sendButton,
              ...(isSendHover ? styles.sendButtonHover : {})
            }}
          >
            ➤
          </button>
        </div>
      </div>
    </div>
  );
}

const styles = {
  container: {
    width: "100%",
    height: "100vh",
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    background: "linear-gradient(135deg, #f0f4ff, #e3f2fd)",
    fontFamily: "'Segoe UI', sans-serif",
    padding: "10px",
    boxSizing: "border-box"
  },
  chatWrapper: {
    width: "100%",
    maxWidth: "75%",
    height: "90vh",
    display: "flex",
    flexDirection: "column",
    backgroundColor: "#fff",
    borderRadius: "16px",
    boxShadow: "0 6px 20px rgba(0,0,0,0.08)",
    overflow: "hidden"
  },
  chatBox: {
    flex: 1,
    overflowY: "auto",
    display: "flex",
    flexDirection: "column",
    gap: "10px",
    padding: "15px",
    backgroundColor: "#fafafa",
    transition: "scrollbar-color 0.3s ease"
  },
  chatBoxHover: {
    scrollbarColor: "#b0b0b0 transparent"
  },
  message: {
    padding: "10px 14px",
    borderRadius: "12px",
    maxWidth: "75%",
    wordBreak: "break-word",
    fontSize: "14px",
    lineHeight: "1.4",
    boxShadow: "0 1px 3px rgba(0,0,0,0.05)"
  },
  chatImage: {
    maxWidth: "100%",
    borderRadius: "8px",
    marginTop: "6px",
    cursor: "zoom-in",
    boxShadow: "0 2px 6px rgba(0,0,0,0.1)"
  },
  link: {
    color: "#1976d2",
    fontWeight: "bold",
    textDecoration: "none"
  },
  inputRow: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    padding: "12px",
    backgroundColor: "#fff",
    borderTop: "1px solid #eee"
  },
  textInput: {
    flex: 1,
    padding: "10px 14px",
    border: "1px solid #ddd",
    borderRadius: "20px",
    outline: "none",
    fontSize: "14px",
    backgroundColor: "#f9f9f9",
    transition: "border 0.2s ease, box-shadow 0.2s ease"
  },
  textInputFocus: {
    border: "1px solid #42a5f5",
    boxShadow: "0 0 4px rgba(66,165,245,0.5)"
  },
  fileInputLabel: {
    backgroundColor: "#f1f1f1",
    padding: "8px 10px",
    borderRadius: "50%",
    cursor: "pointer",
    fontSize: "16px",
    transition: "background-color 0.2s ease, transform 0.15s ease"
  },
  fileInputLabelHover: {
    backgroundColor: "#e0e0e0",
    transform: "scale(1.05)"
  },
  hiddenFileInput: {
    display: "none"
  },
  sendButton: {
    padding: "8px 12px",
    backgroundColor: "#42a5f5",
    color: "#fff",
    border: "none",
    borderRadius: "50%",
    cursor: "pointer",
    fontSize: "16px",
    transition: "background-color 0.2s ease, transform 0.15s ease"
  },
  sendButtonHover: {
    backgroundColor: "#1e88e5",
    transform: "scale(1.05)"
  },
  basicIdeaCard: {
    backgroundColor: "#f9f9ff",
    border: "1px solid #d1e0ff",
    borderRadius: "12px",
    padding: "12px 16px",
    margin: "10px 15px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.05)"
  },
  lightbox: {
    position: "fixed",
    top: 0,
    left: 0,
    width: "100%",
    height: "100%",
    background: "rgba(0,0,0,0.85)",
    display: "flex",
    flexDirection: "column",
    justifyContent: "center",
    alignItems: "center",
    zIndex: 1000
  },
  closeBtn: {
    position: "absolute",
    top: "20px",
    right: "30px",
    fontSize: "28px",
    color: "#fff",
    background: "transparent",
    border: "none",
    cursor: "pointer"
  },
  lightboxImage: {
    maxWidth: "90%",
    maxHeight: "80%",
    borderRadius: "8px",
    boxShadow: "0 4px 15px rgba(0,0,0,0.5)"
  },
  navBtns: {
    marginTop: "20px",
    display: "flex",
    gap: "40px"
  },
  navBtn: {
    background: "#fff",
    border: "none",
    padding: "10px 20px",
    borderRadius: "6px",
    cursor: "pointer",
    fontWeight: "bold"
  }
};

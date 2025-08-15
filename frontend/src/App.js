import React, { useState, useRef } from "react";
import axios from "axios";

export default function App() {
  const [messages, setMessages] = useState([
    { sender: "bot", text: "How can I help you with your outfit today?" }
  ]);
  const [input, setInput] = useState("");
  const [image, setImage] = useState(null);
  const fileInputRef = useRef();

  const sendMessage = async () => {
    if (!input && !image) return;

    // Display user's message or image immediately
    const newMessages = [...messages];
    if (input) {
      newMessages.push({ sender: "user", text: input });
    }
    if (image) {
      const imgPreview = URL.createObjectURL(image);
      newMessages.push({ sender: "user", image: imgPreview });
    }
    setMessages(newMessages);

    // Prepare form data for backend
    const formData = new FormData();
    if (input) formData.append("message", input);
    if (image) formData.append("image", image);

    try {
      const res = await axios.post(
        "http://127.0.0.1:8000/api/chat_recommend/",
        formData,
        { headers: { "Content-Type": "multipart/form-data" } }
      );

      if (res.data.done) {
        const rec = res.data.recommendations;

        // Show outfit recommendation
        setMessages(prev => [
          ...prev,
          { sender: "bot", text: res.data.reply },
          { sender: "bot", text: `Main item: ${rec.item || "N/A"}` },
          { sender: "bot", text: `Pair with: ${(rec.pair_with || []).join(", ")}` },
          { sender: "bot", text: `Colors: ${(rec.colors || []).join(", ")}` }
        ]);

        // Show generated image (if available)
        if (rec.image_examples && rec.image_examples.length > 0) {
          setMessages(prev => [
            ...prev,
            { sender: "bot", image: rec.image_examples[0] }
          ]);
        }

        // Show Pinterest link (if available)
        if (rec.pinterest_search_url) {
          setMessages(prev => [
            ...prev,
            {
              sender: "bot",
              text: "🔍 See more ideas on Pinterest",
              link: rec.pinterest_search_url
            }
          ]);
        }

        // Ask follow-up if backend sends it
        if (res.data.follow_up) {
          setMessages(prev => [
            ...prev,
            { sender: "bot", text: res.data.follow_up }
          ]);
        }

      } else {
        // Normal conversation step
        setMessages(prev => [...prev, { sender: "bot", text: res.data.reply }]);
      }
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { sender: "bot", text: "Oops, something went wrong!" }
      ]);
    }

    // Reset inputs
    setInput("");
    setImage(null);
    fileInputRef.current.value = null;
  };

  const handleKeyPress = e => {
    if (e.key === "Enter") {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div style={styles.container}>
      <div style={styles.chatBox}>
        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              ...styles.message,
              alignSelf: msg.sender === "user" ? "flex-end" : "flex-start",
              backgroundColor:
                msg.sender === "user" ? "#DCF8C6" : "#F1F0F0"
            }}
          >
            {msg.text && !msg.link && <div>{msg.text}</div>}
            {msg.image && (
              <img
                src={msg.image}
                alt="outfit"
                style={{
                  maxWidth: "100%",
                  borderRadius: "8px",
                  marginTop: "5px"
                }}
              />
            )}
            {msg.link && (
              <a
                href={msg.link}
                target="_blank"
                rel="noopener noreferrer"
                style={{ color: "#E60023", fontWeight: "bold" }}
              >
                {msg.text}
              </a>
            )}
          </div>
        ))}
      </div>

      <div style={styles.inputRow}>
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Type your message..."
          style={styles.textInput}
        />
        <input
          type="file"
          ref={fileInputRef}
          onChange={e => setImage(e.target.files[0])}
          style={styles.fileInput}
        />
        <button onClick={sendMessage} style={styles.sendButton}>
          Send
        </button>
      </div>
    </div>
  );
}

const styles = {
  container: {
    width: "100%",
    maxWidth: "600px",
    margin: "0 auto",
    display: "flex",
    flexDirection: "column",
    height: "100vh",
    padding: "20px"
  },
  chatBox: {
    flex: 1,
    overflowY: "auto",
    display: "flex",
    flexDirection: "column",
    gap: "10px",
    marginBottom: "10px"
  },
  message: {
    padding: "10px 15px",
    borderRadius: "10px",
    maxWidth: "70%"
  },
  inputRow: {
    display: "flex",
    gap: "5px"
  },
  textInput: {
    flex: 1,
    padding: "10px",
    border: "1px solid #ccc",
    borderRadius: "5px"
  },
  fileInput: {
    flex: "0 0 auto"
  },
  sendButton: {
    padding: "10px 15px",
    backgroundColor: "#007BFF",
    color: "#fff",
    border: "none",
    borderRadius: "5px"
  }
};

import React, { useState } from "react";
import axios from "axios";

function App() {
  const [form, setForm] = useState({
    query: "",
    occasion: "",
    theme: "",
    vibe: "",
    image: null
  });


  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [lightboxImg, setLightboxImg] = useState(null);


  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm({ ...form, [name]: value });
  };

  const handleImageChange = (e) => {
    setForm({ ...form, image: e.target.files[0] });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      let res;

      if (form.image) {
        // Use image endpoint
        const formData = new FormData();
        formData.append("image", form.image);
        formData.append("occasion", form.occasion);
        formData.append("theme", form.theme);
        formData.append("vibe", form.vibe);
        formData.append("query", form.query);

        res = await axios.post("http://127.0.0.1:8000/api/recommend_image/", formData, {
          headers: { "Content-Type": "multipart/form-data" }
        });
      } else {
        // Use text endpoint
        res = await axios.get("http://127.0.0.1:8000/api/recommend/", {
          params: form
        });
      }

      const recommendation = res.data.recommendations[0];

      // Auto-fill suggestions from AI if using image
      if (form.image && recommendation.item) {
        setForm({
          query: recommendation.item && form.query,
          occasion: recommendation.occasion || form.occasion,
          theme: recommendation.theme || form.theme,
          vibe: recommendation.vibe || form.vibe,
          image: null
        });
      }

      setResult(recommendation);
    } catch (error) {
      console.error("Error fetching recommendations:", error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: "2rem", fontFamily: "Arial, sans-serif" }}>
      <h1>Outfit Recommender</h1>

      <form onSubmit={handleSubmit} style={{ marginBottom: "2rem" }}>
        <input
          type="text"
          name="query"
          placeholder="e.g. red ruffle top"
          value={form.query}
          onChange={handleChange}
        />
        <br />
        <input
          type="text"
          name="occasion"
          placeholder="Occasion"
          value={form.occasion}
          onChange={handleChange}
        />
        <br />
        <input
          type="text"
          name="theme"
          placeholder="Theme"
          value={form.theme}
          onChange={handleChange}
        />
        <br />
        <input
          type="text"
          name="vibe"
          placeholder="Vibe"
          value={form.vibe}
          onChange={handleChange}
        />
        <br />
        <input
          type="file"
          accept="image/*"
          onChange={handleImageChange}
        />
        <br />
        <button type="submit" disabled={loading}>
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      <hr />

      <h2>Recommendations</h2>
      {!result ? (
        <p>No results yet.</p>
      ) : (
        <div>
          <h3>
            Suggested outfit for '{result.item}' with{" "}
            {result.occasion || "any"}, {result.theme || "any"},{" "}
            {result.vibe || "any"} context.
          </h3>
          <p><strong>Query:</strong> {result.item}</p>
          <p>
            <strong>Occasion:</strong> {result.occasion || "—"} |{" "}
            <strong>Theme:</strong> {result.theme || "—"} |{" "}
            <strong>Vibe:</strong> {result.vibe || "—"}
          </p>
          <p><strong>Pair With:</strong> {result.pair_with?.join(", ")}</p>
          <p><strong>Colors:</strong> {result.colors?.join(", ")}</p>

          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          {result.image_examples?.slice(0, 5).map((url, i) => (
            <img
              key={i}
              src={url}
              alt={`Example ${i + 1}`}
              width="180"
              style={{ borderRadius: "8px", objectFit: "cover", cursor: "pointer" }}
              onClick={() => setLightboxImg(url)}
            />
          ))}
        </div>

        {lightboxImg && (
          <div
            style={{
              position: "fixed",
              top: 0,
              left: 0,
              width: "100vw",
              height: "100vh",
              backgroundColor: "rgba(0,0,0,0.8)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              zIndex: 9999,
            }}
            onClick={() => setLightboxImg(null)}
          >
            <img
              src={lightboxImg}
              alt="Expanded"
              style={{ maxWidth: "90%", maxHeight: "90%", borderRadius: "10px" }}
            />
          </div>
        )}


          {result.pinterest_search_url && (
            <div style={{ marginTop: "1rem" }}>
              <a
                href={result.pinterest_search_url}
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  display: "inline-block",
                  padding: "10px 20px",
                  backgroundColor: "#E60023",
                  color: "#fff",
                  borderRadius: "5px",
                  textDecoration: "none",
                  fontWeight: "bold",
                }}
              >
                See more on Pinterest
              </a>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default App;

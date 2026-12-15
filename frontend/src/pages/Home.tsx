import { Link } from "react-router-dom";
import { Activity, Scan, FileText, ShieldCheck, ArrowRight } from "lucide-react";
import "./Home.css";

function Home() {
  return (
    <div className="home-page">

      <nav className="navbar">
        <div className="logo">
          DENT<span>ORA</span>
        </div>

        <div className="nav-links">
          <a href="#home">Home</a>
          <a href="#features">Features</a>
          <a href="#about">About</a>
        </div>

        <Link to="/login" className="login-btn">
          Login
        </Link>
      </nav>

      <section className="hero" id="home">
        <div className="hero-content">
          <span className="hero-tag">
            AI-POWERED DENTAL ANALYSIS
          </span>

          <h1>
            Smarter Dental Imaging,
            <span> Powered by AI.</span>
          </h1>

          <p>
            DENTORA helps dental professionals analyze dental X-rays
            using artificial intelligence, making image analysis
            smarter and more organized.
          </p>

          <Link to="/register" className="get-started-btn">
            Get Started <ArrowRight size={18} />
          </Link>
        </div>

        <div className="hero-visual">
          <div className="scan-card">
            <Scan size={75} />
            <h3>AI Dental Analysis</h3>
            <p>Intelligent X-ray Analysis</p>
            <div className="scan-status">
              <span></span> AI System Ready
            </div>
          </div>
        </div>
      </section>

      <section className="features" id="features">
        <div className="section-heading">
          <span>OUR FEATURES</span>
          <h2>Advanced Tools for Dental Care</h2>
          <p>Smart technology designed to support dental professionals.</p>
        </div>

        <div className="feature-grid">
          <div className="feature-card">
            <Activity size={32} />
            <h3>AI X-ray Analysis</h3>
            <p>AI-assisted analysis of different dental X-ray types.</p>
          </div>

          <div className="feature-card">
            <Scan size={32} />
            <h3>Tooth Detection</h3>
            <p>Detecting teeth and identifying their FDI numbers.</p>
          </div>

          <div className="feature-card">
            <ShieldCheck size={32} />
            <h3>Explainable AI</h3>
            <p>Visual explanations that help understand AI predictions.</p>
          </div>

          <div className="feature-card">
            <FileText size={32} />
            <h3>Medical Reports</h3>
            <p>Organized reports containing dental analysis results.</p>
          </div>
        </div>
      </section>

      <footer className="footer" id="about">
        <div className="logo">
          DENT<span>ORA</span>
        </div>
        <p>AI-powered dental imaging and analysis.</p>
        <p>© 2026 DENTORA. All rights reserved.</p>
      </footer>

    </div>
  );
}

export default Home;
import { useState } from "react";
import { api, setToken } from "../api.js";

export default function AuthPage({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "signup") {
        await api.signup(email, password, name);
      }
      const { access_token } = await api.login(email, password);
      setToken(access_token);
      onLogin(await api.me());
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <div className="brand big">
          <span className="brand-mark">◆</span> DataMaster
        </div>
        <p className="auth-desc">
          사내 기밀문서를 위한 <b>직급 기반 접근제어</b> 문서 지식 에이전트
        </p>
        <div className="auth-tabs">
          <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>
            로그인
          </button>
          <button className={mode === "signup" ? "active" : ""} onClick={() => setMode("signup")}>
            회원가입
          </button>
        </div>
        <form onSubmit={submit}>
          {mode === "signup" && (
            <input
              placeholder="이름"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          )}
          <input
            type="email"
            placeholder="회사 이메일"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <input
            type="password"
            placeholder="비밀번호 (8자 이상)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={8}
            required
          />
          {error && <div className="error-box">{error}</div>}
          <button className="btn primary full" disabled={busy}>
            {busy ? "처리 중…" : mode === "login" ? "로그인" : "가입하고 시작하기"}
          </button>
        </form>
        <p className="auth-hint">
          {mode === "signup"
            ? "최초 가입자는 관리자(임원)로, 이후 가입자는 사원으로 등록됩니다."
            : "계정이 없다면 회원가입 탭에서 등록하세요."}
        </p>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../api.js";
import { RankBadge } from "../components.jsx";

export default function AdminPage({ user, ranks }) {
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");
  const [savingId, setSavingId] = useState(null);

  const refresh = () => api.listUsers().then(setUsers).catch((e) => setError(e.message));
  useEffect(() => {
    refresh();
  }, []);

  const changeRank = async (target, rankLevel) => {
    setError("");
    setSavingId(target.id);
    try {
      await api.updateUser(target.id, rankLevel);
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="admin-page">
      <div className="page-head">
        <div>
          <h1>직원 관리</h1>
          <p className="muted">
            직급을 변경하면 <b>재로그인·재인덱싱 없이 즉시</b> 문서 열람 범위가 바뀝니다 (권한은 요청 시점에 평가).
          </p>
        </div>
      </div>
      {error && <div className="error-box">{error}</div>}
      <table className="table">
        <thead>
          <tr>
            <th>이름</th>
            <th>이메일</th>
            <th>현재 직급</th>
            <th>직급 변경</th>
            <th>권한</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id}>
              <td>
                {u.name}
                {u.id === user.id && <span className="muted small"> (나)</span>}
              </td>
              <td className="muted">{u.email}</td>
              <td>
                <RankBadge level={u.rank_level} ranks={ranks} />
              </td>
              <td>
                <select
                  value={u.rank_level}
                  disabled={savingId === u.id}
                  onChange={(e) => changeRank(u, Number(e.target.value))}
                >
                  {Object.entries(ranks).map(([lv, label]) => (
                    <option key={lv} value={lv}>
                      {label}
                    </option>
                  ))}
                </select>
                {savingId === u.id && <span className="muted small"> 저장 중…</span>}
              </td>
              <td>{u.is_admin ? <span className="admin-tag">관리자</span> : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

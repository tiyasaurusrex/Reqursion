"use client";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, post, token, setToken } from "../lib/api";

const sections = [["overview","Overview","◈"],["projects","Projects","▦"],["recordings","Recordings","≡"],["sessions","Sessions","◷"],["replays","Replay runs","↻"],["environments","Environments","◎"],["settings","Settings","⚙"]];
const safeMethods = ["GET","HEAD","OPTIONS"];
const allMethods = ["GET","HEAD","OPTIONS","POST","PUT","PATCH","DELETE"];
function date(v) { return v ? new Date(v).toLocaleString() : "—"; }
function pathOf(v) { try { const u = new URL(v); return u.pathname + u.search; } catch { return v; } }
function Badge({ value }) { return <span className={"badge " + (value >= 500 ? "bad" : value >= 400 ? "warn" : "good")}>{value}</span>; }
function Method({ value }) { return <span className="method">{value}</span>; }
function Brand() { return <span className="brand"><span className="mark">↺</span>Reqursion</span>; }
function ErrorBox({ error }) { return error ? <div className="error" role="alert">{error}</div> : null; }
function Json({ value }) { return <pre>{value === null || value === undefined ? "No body captured" : JSON.stringify(value, null, 2)}</pre>; }
function Landing({ go }) {
  return <div className="landing"><header className="public-head"><Brand/><div className="actions"><button className="ghost" onClick={()=>go("/login")}>Log in</button><button onClick={()=>go("/signup")}>Get started</button></div></header>
    <main className="hero"><div className="eyebrow">HTTP DEBUGGING WORKSPACE</div><h1>Understand what changed<br/>in every request.</h1><p>Capture real API traffic, replay it in a test environment, and inspect the differences in one workspace.</p>
    <div className="actions"><button onClick={()=>go("/signup")}>Create an account →</button><button className="ghost" onClick={()=>go("/login")}>Open workspace</button></div>
    <div className="terminal"><div className="terminal-top"><i/><i/><i/><span>Recording · POST /api/orders</span></div><div className="terminal-body"><div><span className="muted">Original response</span><h3><Badge value={500}/> Internal error</h3><code>{'{ "error": "Coupon validation failed" }'}</code></div><div><span className="muted">Replay response</span><h3><Badge value={200}/> OK</h3><code>{'{ "status": "success", "total": 800 }'}</code></div></div></div></main></div>;
}
function Auth({ mode, go, onAuth }) {
  const [error,setError]=useState(""); const [busy,setBusy]=useState(false);
  async function submit(e) { e.preventDefault(); setBusy(true); setError(""); const f=new FormData(e.currentTarget);
    try { const r=await post("/auth/"+mode,{email:f.get("email"),password:f.get("password")}); setToken(r.access_token); onAuth(); go("/dashboard/overview"); } catch(e) {setError(e.message);} finally {setBusy(false);} }
  return <div className="auth"><button className="ghost" onClick={()=>go("/")}><Brand/></button><form className="card auth-card" onSubmit={submit}><div className="eyebrow">YOUR WORKSPACE</div><h1>{mode==="signup"?"Create an account":"Welcome back"}</h1>
    <ErrorBox error={error}/><label>Email<input name="email" type="email" required autoComplete="email"/></label><label>Password<input name="password" type="password" required minLength={mode==="signup"?8:1} autoComplete={mode==="signup"?"new-password":"current-password"}/></label>
    <button disabled={busy}>{busy?"Working…":mode==="signup"?"Create account":"Log in"}</button><p>{mode==="signup"?"Already have an account?":"New to Reqursion?"} <button type="button" className="link" onClick={()=>go(mode==="signup"?"/login":"/signup")}>{mode==="signup"?"Log in":"Sign up"}</button></p></form></div>;
}
function useData(path, revision=0) {
  const [state,setState]=useState({data:null,error:"",loading:!!path});
  useEffect(()=>{ let active=true; if (!path) {setState({data:null,error:"",loading:false}); return;} setState({data:null,error:"",loading:true});
    api(path).then(data=>active&&setState({data,error:"",loading:false})).catch(e=>active&&setState({data:null,error:e.message,loading:false})); return ()=>{active=false;};
  },[path,revision]); return state;
}
function Empty({ children }) { return <div className="empty">{children}</div>; }
function Table({ rows, onOpen }) {
  if (!rows?.length) return <Empty>No recordings yet. Connect an application to start capturing traffic.</Empty>;
  return <div className="table-wrap"><table><thead><tr><th>Method</th><th>Endpoint</th><th>Status</th><th>Duration</th><th>Captured</th></tr></thead>
    <tbody>{rows.map(r=><tr key={r.id} className="click" onClick={()=>onOpen(r.id)}><td><Method value={r.method}/></td><td><button className="link mono" onClick={e=>{e.stopPropagation();onOpen(r.id);}}>{pathOf(r.url)}</button></td><td><Badge value={r.response_status}/></td><td>{r.duration_ms} ms</td><td>{date(r.started_at)}</td></tr>)}</tbody></table></div>;
}
function Dashboard({ parts, go, logout }) {
  const [rev,setRev]=useState(0), [notice,setNotice]=useState(""), [error,setError]=useState("");
  const projects=useData("/projects",rev);
  const list=projects.data || [];
  const selected=parts[1] || (typeof window!=="undefined" ? sessionStorage.getItem("reqursion_project") : null);
  const project=list.find(p=>p.id===selected) || list[0];
  const section=parts[0] || "overview";
  const detail=parts[2];
  const prefix=project?"/projects/"+project.id:"";
  const refresh=()=>setRev(v=>v+1);
  function nav(s,id) { if (id) sessionStorage.setItem("reqursion_project",id); go("/dashboard/"+s+(id||project ? "/"+(id||project.id):"")); }
  function selectProject(id) { sessionStorage.setItem("reqursion_project",id); go("/dashboard/"+section+"/"+id); }
  async function action(fn) {setError("");setNotice("");try {await fn();refresh();} catch(e){setError(e.message);} }
  function keyNotice(key) {setNotice("Save this key now. It is shown only once.\n"+key);}
  const openRecording=id=>go("/dashboard/recordings/"+project.id+"/"+id);
  return <div className="shell"><aside><Brand/><div className="side-label">WORKSPACE</div><nav>{sections.map(([s,label,icon])=><button key={s} className={section===s?"nav active":"nav"} onClick={()=>nav(s)}><span>{icon}</span>{label}</button>)}</nav><button className="nav logout" onClick={logout}>↗　Log out</button></aside>
    <main className="workspace"><div className="topbar"><div><span className="muted">Workspace / </span>{sections.find(s=>s[0]===section)?.[1] || "Overview"}</div>
      <select aria-label="Current project" value={project?.id || ""} onChange={e=>selectProject(e.target.value)}><option value="" disabled>Select project</option>{list.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></div>
      <div className="content"><ErrorBox error={error || projects.error}/>{notice && <div className="notice"><strong>Project key</strong><pre>{notice}</pre><button className="ghost" onClick={()=>setNotice("")}>Dismiss</button></div>}
      {projects.loading ? <Empty>Loading workspace…</Empty> : section==="projects" || !project ? <Projects list={list} action={action} keyNotice={keyNotice} nav={nav}/> :
      section==="overview" ? <Overview prefix={prefix} rev={rev} open={openRecording} nav={nav}/> :
      section==="recordings" && detail ? <RecordingDetail key={detail} prefix={prefix} id={detail} rev={rev} action={action} go={go} nav={nav} project={project}/> :
      section==="recordings" ? <Recordings key={project.id} prefix={prefix} rev={rev} open={openRecording}/> :
      section==="sessions" ? <Sessions prefix={prefix} rev={rev} nav={nav} project={project}/> :
      section==="replays" ? <Replays key={detail || "list"} prefix={prefix} rev={rev} id={detail} go={go} project={project} open={openRecording}/> :
      section==="environments" ? <Environments prefix={prefix} rev={rev} action={action} /> :
      section==="settings" ? <><h1>Project settings</h1><div className="card"><h2>{project.name}</h2><p>Key prefix <code>{project.api_key_prefix}…</code></p><button className="danger" onClick={()=>{if(confirm("Rotate the ingestion key? Existing integrations will stop working.")) action(async()=>{const r=await post(prefix+"/keys/rotate");keyNotice(r.api_key);});}}>Rotate API key</button></div></> : null}
      </div></main></div>;
}
function Projects({ list, action, keyNotice, nav }) {
  async function create(e) { e.preventDefault();const f=new FormData(e.currentTarget); await action(async()=>{const p=await post("/projects",{name:f.get("name"),description:f.get("description") || null});keyNotice(p.api_key);nav("overview",p.id);}); }
  return <><div className="heading"><div><div className="eyebrow">WORKSPACE</div><h1>Projects</h1></div></div><div className="card"><h2>Create a project</h2><form className="form" onSubmit={create}><label>Name<input name="name" required maxLength={120}/></label><label>Description<input name="description" maxLength={2000}/></label><button>Create project</button></form></div>
  <div className="card"><h2>Your projects</h2>{list.length?list.map(p=><div className="line" key={p.id}><div><strong>{p.name}</strong><p>{p.description}</p></div><button className="ghost" onClick={()=>nav("overview",p.id)}>Open</button></div>):<Empty>Create your first project to connect an application.</Empty>}</div></>;
}
function Overview({prefix,rev,open,nav}) {
  const {data,error,loading}=useData(prefix+"/overview",rev);
  return <><div className="eyebrow">PROJECT</div><h1>Overview</h1><p className="intro">A summary of captured traffic and replay activity.</p><ErrorBox error={error}/>
    {loading?<Empty>Loading overview…</Empty>:data && <>{data.recordings===0 && <div className="card"><h2>Connect your application</h2><p>Use the project API key with the Python ASGI or Express middleware, or send JSON to the ingestion endpoint.</p><p>Find setup examples in the repository’s integration guide. Rotate the key in Settings if you need a new one.</p><button className="ghost" onClick={()=>nav("settings")}>Project settings</button></div>}<div className="stats">{[["Recorded requests",data.recordings],["Replay runs",data.replays],["Environments",data.environments]].map(([label,v])=><div className="card stat" key={label}><span>{label}</span><strong>{v}</strong></div>)}</div>
    <div className="card"><div className="line"><h2>Recent recordings</h2><button className="ghost" onClick={()=>nav("recordings")}>View all</button></div><Table rows={data.recent} onOpen={open}/></div></>}</>;
}
function Recordings({prefix,rev,open}) {
  const [filters,setFilters]=useState(()=>({})),[page,setPage]=useState(1);
  const [initialSession,setInitialSession]=useState("");
  useEffect(()=>{const session=sessionStorage.getItem("reqursion_session_filter");if(session){setInitialSession(session);setFilters({session});sessionStorage.removeItem("reqursion_session_filter");}},[]);
  const qs=new URLSearchParams({...filters,page:String(page),page_size:"25"}).toString();
  const {data,error,loading}=useData(prefix+"/recordings?"+qs,rev);
  function apply(e){e.preventDefault();const f=new FormData(e.currentTarget);const entries=Object.fromEntries([...f.entries()].filter(([,v])=>v));for(const k of ["since","until"])if(entries[k])entries[k]=new Date(entries[k]).toISOString();setFilters(entries);setPage(1);}
  return <><div className="eyebrow">TRAFFIC</div><h1>Recordings</h1><form className="filters" onSubmit={apply}>
    <select name="method" defaultValue=""><option value="">All methods</option>{allMethods.map(m=><option key={m}>{m}</option>)}</select>
    <input name="status" type="number" min="100" max="599" placeholder="Status"/><input name="endpoint" placeholder="Endpoint"/><input name="session" placeholder="Session ID" key={initialSession} defaultValue={initialSession}/>
    <label>From<input name="since" type="datetime-local"/></label><label>To<input name="until" type="datetime-local"/></label><button>Apply</button></form>
    <ErrorBox error={error}/><div className="card">{loading?<Empty>Loading recordings…</Empty>:<Table rows={data?.items} onOpen={open}/>}
    <div className="pagination"><button className="ghost" disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Previous</button><span>Page {page} of {data?.pages || 1}</span><button className="ghost" disabled={!data || page>=data.pages} onClick={()=>setPage(p=>p+1)}>Next</button></div></div></>;
}
function RecordingDetail({prefix,id,rev,action,go,nav,project}) {
  const record=useData(prefix+"/recordings/"+id,rev), env=useData(prefix+"/environments",rev);
  const r=record.data;
  async function replay(e){e.preventDefault();const f=new FormData(e.currentTarget);const unsafe=!safeMethods.includes(r.method);
    if(unsafe && !confirm("This request may change data in the target environment. Continue?"))return;
    await action(async()=>{const job=await post(prefix+"/replay-jobs",{recording_id:id,environment_id:f.get("environment"),confirm_unsafe:unsafe});go("/dashboard/replays/"+project.id+"/"+job.id);});}
  return <><button className="link" onClick={()=>nav("recordings")}>← Recordings</button><ErrorBox error={record.error || env.error}/>
    {!r?<Empty>Loading recording…</Empty>:<><div className="heading"><div><div className="eyebrow">RECORDING</div><h1><Method value={r.method}/> {pathOf(r.url)}</h1></div>
    <button className="danger" onClick={()=>{if(confirm("Delete this recording and its replay history?"))action(async()=>{await api(prefix+"/recordings/"+id,{method:"DELETE"});nav("recordings");});}}>Delete</button></div>
    <p className="intro">{date(r.started_at)} · {r.duration_ms} ms {r.session_id && " · Session "+r.session_id}</p>
    <div className="grid2"><div className="card"><h2>Request</h2><h3>URL</h3><p className="mono">{r.url}</p><h3>Headers</h3><Json value={r.request_headers}/><h3>Query parameters</h3><Json value={r.query_params}/><h3>Body</h3><Json value={r.request_body}/></div>
    <div className="card"><h2>Original response <Badge value={r.response_status}/></h2><h3>Headers</h3><Json value={r.response_headers}/><h3>Body</h3><Json value={r.response_body}/></div></div>
    <div className="card"><h2>Replay request</h2><form className="form" onSubmit={replay}><label>Environment<select name="environment" required><option value="">Choose environment</option>{env.data?.filter(x=>x.enabled).map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label><button disabled={!env.data?.length}>Queue replay</button></form></div></>}</>;
}
function Sessions({prefix,rev,nav,project}) {
  const {data,error,loading}=useData(prefix+"/sessions",rev);
  return <><div className="eyebrow">TRAFFIC</div><h1>Sessions</h1><ErrorBox error={error}/><div className="card">{loading?<Empty>Loading sessions…</Empty>:!data?.length?<Empty>No session IDs have been captured yet. Set a session ID in your SDK integration.</Empty>:data.map(s=><div className="line" key={s.session_id}><div><strong>{s.session_id}</strong><p>{s.count} recordings · {date(s.last_activity)}</p></div><button className="ghost" onClick={()=>{sessionStorage.setItem("reqursion_session_filter",s.session_id);nav("recordings",project.id);}}>Browse recordings</button></div>)}</div></>;
}
function Environments({prefix,rev,action}) {
  const env=useData(prefix+"/environments",rev), agents=useData(prefix+"/agents",rev);
  const [newToken,setNewToken]=useState("");
  async function register(e){e.preventDefault();const f=new FormData(e.currentTarget); await action(async()=>{const a=await post(prefix+"/agents",{name:f.get("name")});setNewToken(a.token);});}
  async function create(e){e.preventDefault();const f=new FormData(e.currentTarget);await action(async()=>{await post(prefix+"/environments",{name:f.get("name"),agent_id:f.get("agent"),base_url:f.get("url"),timeout_seconds:Number(f.get("timeout")),allowed_methods:f.getAll("methods"),excluded_paths:String(f.get("excluded")||"").split(",").map(x=>x.trim()).filter(Boolean)});});}
  return <><div className="eyebrow">REPLAY SETUP</div><h1>Environments</h1><ErrorBox error={env.error||agents.error}/>
    <div className="card"><h2>Register an agent</h2><form className="form" onSubmit={register}><label>Agent name<input name="name" required/></label><button>Register agent</button></form>
    {newToken && <div className="notice">Save this agent token securely.<pre>{newToken}</pre><button className="ghost" onClick={()=>setNewToken("")}>Dismiss</button></div>}
    {agents.data?.map(a=><div className="line" key={a.id}><div><strong>{a.name}</strong><p>Last seen {date(a.last_seen_at)}</p></div><button className="ghost" onClick={()=>{if(confirm("Revoke this agent?"))action(()=>api(prefix+"/agents/"+a.id,{method:"DELETE"}));}}>Revoke</button></div>)}</div>
    <div className="card"><h2>Configure a target</h2><p>Approve the same base URL in the local agent configuration before replaying.</p>
    <form className="form" onSubmit={create}><label>Name<input name="name" required/></label><label>Base URL<input name="url" type="url" placeholder="http://127.0.0.1:9000" required/></label>
    <label>Agent<select name="agent" required><option value="">Choose agent</option>{agents.data?.filter(a=>a.is_active).map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
    <label>Timeout (seconds)<input name="timeout" type="number" min="1" max="60" defaultValue="10" required/></label>
    <fieldset><legend>Allowed methods</legend>{allMethods.map(m=><label className="check" key={m}><input type="checkbox" name="methods" value={m} defaultChecked={safeMethods.includes(m)}/>{m}</label>)}</fieldset>
    <label>Excluded path prefixes (comma separated)<input name="excluded" placeholder="/admin,/payments"/></label><button>Create environment</button></form></div>
    <div className="card"><h2>Configured environments</h2>{env.data?.length?env.data.map(x=><div className="line" key={x.id}><div><strong>{x.name}</strong><p>{x.base_url} · {x.allowed_methods.join(", ")}</p><code>{x.id}</code></div><button className="ghost" disabled={!x.enabled} onClick={()=>action(()=>api(prefix+"/environments/"+x.id,{method:"DELETE"}))}>{x.enabled?"Disable":"Disabled"}</button></div>):<Empty>No environments configured.</Empty>}</div></>;
}
function Replays({prefix,rev,id,go,project,open}) {
  const {data,error,loading}=useData(prefix+"/replay-jobs"+(id?"/"+id:""),rev);
  const [tick,setTick]=useState(0);
  useEffect(()=>{if(!id || !data || !["pending","assigned","running"].includes(data.status))return;const t=setTimeout(()=>setTick(x=>x+1),3000);return ()=>clearTimeout(t);},[id,data,tick]);
  const live=useData(id?prefix+"/replay-jobs/"+id:null,tick+rev);
  const job=live.data || (id?data:null);
  const original=useData(id && job ? prefix+"/recordings/"+job.recording_id : null,rev);
  const environments=useData(id ? prefix+"/environments" : null,rev);
  if(id) {const c=job?.result?.comparison;return <><button className="link" onClick={()=>go("/dashboard/replays/"+project.id)}>← Replay runs</button><h1>Replay comparison</h1><ErrorBox error={error||live.error}/>
    {!job?<Empty>Loading replay…</Empty>:<><div className="card"><div className="line"><h2>Run status</h2><span className="method">{job.status}</span></div><p>{date(job.created_at)} {job.error && " · "+job.error}</p><button className="ghost" onClick={()=>open(job.recording_id)}>View original recording</button></div>
    {c && <><div className="stats"><div className="card stat"><span>Original status</span><strong>{c.status.before}</strong></div><div className="card stat"><span>Replay status</span><strong>{c.status.after}</strong></div><div className="card stat"><span>Replay duration</span><strong>{c.duration_ms.after} ms</strong></div></div>
    <div className="card"><h2>Body differences</h2>{c.truncated && <p>Replay response was truncated.</p>}{c.body.length?c.body.map((d,i)=><div className="diff" key={i}><span className="method">{d.kind}</span> <code>{d.path}</code><Json value={d}/></div>):<Empty>No body differences.</Empty>}</div>
    <p className="intro">Environment · {environments.data?.find(e=>e.id===job.environment_id)?.name || "Configured target"}</p>
    <div className="grid2"><div className="card"><h2>Original response</h2><Json value={original.data?.response_body}/></div><div className="card"><h2>Replay response</h2><Json value={job.result.body}/></div></div>
    <div className="card"><h2>Header differences</h2><Json value={c.headers}/></div></>}</>}</>;}
  return <><div className="eyebrow">REPLAY</div><h1>Replay runs</h1><ErrorBox error={error}/><div className="card">{loading?<Empty>Loading runs…</Empty>:!data?.length?<Empty>Open a recording to queue a replay.</Empty>:data.map(j=><div className="line" key={j.id}><div><strong>{j.status}</strong><p>{date(j.created_at)}</p></div><button className="ghost" onClick={()=>go("/dashboard/replays/"+project.id+"/"+j.id)}>View run</button></div>)}</div></>;
}
export default function Product() {
  const path=usePathname(),router=useRouter();const [ready,setReady]=useState(false),[signed,setSigned]=useState(false);
  useEffect(()=>{setSigned(!!token());setReady(true);},[]);
  const go=p=>router.push(p);
  const parts=path.split("/").filter(Boolean);
  function logout(){setToken(null);setSigned(false);go("/");}
  if(parts[0]==="login" || parts[0]==="signup")return <Auth key={parts[0]} mode={parts[0]} go={go} onAuth={()=>setSigned(true)}/>;
  if(parts[0]==="dashboard") {
    if(!ready)return <Empty>Loading workspace…</Empty>;
    if(!signed)return <Auth mode="login" go={go} onAuth={()=>setSigned(true)}/>;
    return <Dashboard parts={parts.slice(1)} go={go} logout={logout}/>;
  }
  return <Landing go={go}/>;
}

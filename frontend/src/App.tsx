import { FormEvent, useEffect, useState } from "react";
import { NavLink, Route, Routes, useNavigate } from "react-router-dom";
import axios from "axios";
import {
  Activity, BarChart3, BrainCircuit, Database, Download, Gauge, LayoutDashboard,
  LogOut, Menu, Play, Search, Settings, ShieldCheck, Sparkles, UploadCloud
} from "lucide-react";

const api = axios.create({ baseURL: "/api" });
api.interceptors.request.use(config => {
  const token = localStorage.getItem("autonomiq_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

type Dataset = { id: string; name: string; row_count: number; column_count: number; created_at: string };
type Insight = { id: string; title: string; description: string; domain: string; priority: string; evidence_strength: number; confidence: number; recommendation: string; limitations: string };

const nav = [
  ["/", "Executive Overview", LayoutDashboard],
  ["/workspace", "Data Workspace", Database],
  ["/analysis", "Autonomous Analysis", BrainCircuit],
  ["/insights", "Insights Explorer", Sparkles],
  ["/root-cause", "Root Cause", Search],
  ["/predict", "Predictive Intelligence", BarChart3],
  ["/simulator", "Impact Simulator", Gauge],
  ["/reports", "Reports", Download],
];

function Shell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  return (
    <div className="app-shell">
      <aside className={open ? "sidebar open" : "sidebar"}>
        <div className="brand"><div className="brand-mark">A</div><div><strong>AUTONOMIQ</strong><span>Decision Intelligence</span></div></div>
        <nav>{nav.map(([path, label, Icon]) => (
          <NavLink key={String(path)} to={String(path)} onClick={() => setOpen(false)} className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
            <Icon size={18} /><span>{String(label)}</span>
          </NavLink>
        ))}</nav>
        <div className="sidebar-bottom">
          <NavLink to="/settings" className="nav-item"><Settings size={18} /><span>Settings</span></NavLink>
          <button className="logout" onClick={() => { localStorage.removeItem("autonomiq_token"); navigate("/login"); }}><LogOut size={18} /> Sign out</button>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <button className="icon-button mobile-menu" onClick={() => setOpen(!open)}><Menu size={20} /></button>
          <div className="search"><Search size={16} /><span>Search datasets, insights, and analyses</span><kbd>⌘ K</kbd></div>
          <div className="status"><span className="live-dot" /> Systems operational</div>
          <div className="avatar">AO</div>
        </header>
        <div className="content">{children}</div>
      </main>
    </div>
  );
}

function useDatasets() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    api.get("/datasets").then(r => setDatasets(r.data)).catch(() => setDatasets([])).finally(() => setLoading(false));
  }, []);
  return { datasets, loading };
}

function PageHeader({ eyebrow, title, action }: { eyebrow: string; title: string; action?: React.ReactNode }) {
  return <div className="page-header"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1></div>{action}</div>;
}

function Overview() {
  const { datasets, loading } = useDatasets();
  const [insights, setInsights] = useState<Insight[]>([]);
  const [activeDataset, setActiveDataset] = useState("");
  const [numericColumns, setNumericColumns] = useState<string[]>([]);
  const [activeColumn, setActiveColumn] = useState("");
  const [chartRows, setChartRows] = useState<Record<string, unknown>[]>([]);
  const [chartLoading, setChartLoading] = useState(false);
  const [chartError, setChartError] = useState("");

  useEffect(() => {
    api.get("/insights").then(r => setInsights(r.data)).catch(() => setInsights([]));
  }, []);

  useEffect(() => {
    if (!activeDataset && datasets.length) setActiveDataset(datasets[0].id);
  }, [activeDataset, datasets]);

  useEffect(() => {
    if (!activeDataset) {
      setChartRows([]);
      setNumericColumns([]);
      setActiveColumn("");
      return;
    }

    let cancelled = false;
    setChartLoading(true);
    setChartError("");
    api.get(`/datasets/${activeDataset}/preview`, { params: { limit: 50 } })
      .then(({ data }) => {
        if (cancelled) return;
        const columns = (data.columns as string[]).filter(column =>
          data.rows.some((row: Record<string, unknown>) =>
            row[column] !== null && row[column] !== "" && Number.isFinite(Number(row[column]))
          )
        );
        setNumericColumns(columns);
        setActiveColumn(current => columns.includes(current) ? current : columns[0] || "");
        setChartRows(data.rows);
      })
      .catch(() => {
        if (!cancelled) setChartError("Could not load a dataset preview.");
      })
      .finally(() => {
        if (!cancelled) setChartLoading(false);
      });

    return () => { cancelled = true; };
  }, [activeDataset]);

  const signal = chartRows.flatMap((row, index) => {
    const value = Number(row[activeColumn]);
    return Number.isFinite(value) ? [{ row: index + 1, value }] : [];
  });
  const minimum = signal.length ? Math.min(...signal.map(point => point.value)) : null;
  const maximum = signal.length ? Math.max(...signal.map(point => point.value)) : null;
  const average = signal.length ? signal.reduce((total, point) => total + point.value, 0) / signal.length : null;
  const chartPoints = signal.map((point, index) => {
    const spread = (maximum ?? 0) - (minimum ?? 0) || 1;
    return {
      ...point,
      x: signal.length === 1 ? 420 : 52 + (index / (signal.length - 1)) * 728,
      y: 18 + ((maximum ?? 0) - point.value) / spread * 164,
    };
  });
  const linePath = chartPoints.map((point, index) => `${index ? "L" : "M"} ${point.x} ${point.y}`).join(" ");
  const areaPath = chartPoints.length ? `${linePath} L ${chartPoints[chartPoints.length - 1].x} 190 L ${chartPoints[0].x} 190 Z` : "";

  return <>
    <div className="overview-welcome">
      <div>
        <span className="eyebrow">YOUR BUSINESS, AT A GLANCE</span>
        <h1>Good decisions start with <span>good evidence.</span></h1>
        <p>Explore what your business data is telling you today.</p>
      </div>
      <button className="primary" onClick={() => location.href = "/workspace"}><UploadCloud size={16} /> Add a dataset</button>
    </div>
    {loading ? <div className="loading-grid">{[1,2,3,4].map(i => <div className="skeleton" key={i} />)}</div> : <>
      <section className="metric-grid">
        <Metric label="Datasets" value={String(datasets.length)} detail="Connected to your workspace" icon={Database} />
        <Metric label="Records" value={datasets.reduce((n, d) => n + (d.row_count || 0), 0).toLocaleString()} detail="Across your datasets" icon={Activity} />
        <Metric label="Discovered insights" value={String(insights.length)} detail="Computed from your data" icon={Sparkles} />
        <Metric label="Data sources" value={datasets.length ? "Connected" : "Not connected"} detail={datasets.length ? "Ready to investigate" : "Upload to get started"} icon={ShieldCheck} />
      </section>
      <section className="overview-grid">
        <article className="panel chart-panel">
          <div className="panel-head">
            <div><span>DATA EXPLORER</span><h2>Explore a data signal</h2><p className="panel-subtitle">A preview of values from your uploaded dataset.</p></div>
            <div className="chart-controls">
              <select aria-label="Select dataset" value={activeDataset} onChange={event => setActiveDataset(event.target.value)}>
                <option value="">Choose dataset</option>
                {datasets.map(dataset => <option value={dataset.id} key={dataset.id}>{dataset.name}</option>)}
              </select>
              {numericColumns.length > 0 && <select aria-label="Select numeric column" value={activeColumn} onChange={event => setActiveColumn(event.target.value)}>
                {numericColumns.map(column => <option value={column} key={column}>{column}</option>)}
              </select>}
            </div>
          </div>
          {chartLoading ? <div className="chart-placeholder"><div className="skeleton chart-skeleton" /></div> :
            chartError ? <Empty text={chartError} /> :
            signal.length > 1 ? <>
              <div className="chart-summary">
                <div><span>FIELD</span><strong>{activeColumn}</strong></div>
                <div><span>PREVIEW AVG</span><strong>{average?.toLocaleString(undefined, { maximumFractionDigits: 2 })}</strong></div>
                <div><span>RANGE</span><strong>{minimum?.toLocaleString(undefined, { maximumFractionDigits: 2 })} – {maximum?.toLocaleString(undefined, { maximumFractionDigits: 2 })}</strong></div>
                <small>First {signal.length} available rows</small>
              </div>
              <div className="chart">
                <svg className="signal-chart" viewBox="0 0 800 220" role="img" aria-label={`${activeColumn} values for the first ${signal.length} dataset rows`}>
                  <defs><linearGradient id="signal-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8293ff" stopOpacity=".28"/><stop offset="100%" stopColor="#8293ff" stopOpacity="0"/></linearGradient></defs>
                  {[18, 59, 100, 141, 182].map(y => <line key={y} x1="52" x2="780" y1={y} y2={y} stroke="#20283c" strokeDasharray="3 5"/>)}
                  <path d={areaPath} fill="url(#signal-fill)"/>
                  <path d={linePath} fill="none" stroke="#8b9aff" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round"/>
                  {chartPoints.map(point => <circle key={point.row} cx={point.x} cy={point.y} r="3" fill="#aeb8ff" stroke="#11182a" strokeWidth="1.5"><title>Row {point.row}: {point.value.toLocaleString()}</title></circle>)}
                  <text x="52" y="211" fill="#77819a" fontSize="10">Row 1</text>
                  <text x="780" y="211" textAnchor="end" fill="#77819a" fontSize="10">Row {signal[signal.length - 1].row}</text>
                  <text x="5" y="22" fill="#77819a" fontSize="9">{maximum?.toLocaleString(undefined, { maximumFractionDigits: 2 })}</text>
                  <text x="5" y="185" fill="#77819a" fontSize="9">{minimum?.toLocaleString(undefined, { maximumFractionDigits: 2 })}</text>
                </svg>
              </div>
            </> :
            <Empty text={datasets.length ? "Select a dataset with numeric values to explore its signal." : "Upload your first dataset to see real values and discoveries here."} />}
        </article>
        <article className="panel">
          <div className="panel-head"><div><span>FROM YOUR DATA</span><h2>Recent discoveries</h2></div><NavLink className="subtle-link" to="/insights">All insights <span>→</span></NavLink></div>
          {insights.length ? insights.slice(0,4).map((insight, i) => <div className="insight-row" key={insight.id}><span className={`priority-dot p${i % 3}`}/><div><strong>{insight.title}</strong><p>{insight.description}</p></div><b>{Math.round(insight.confidence * 100)}%</b></div>) : <Empty text="Upload a dataset to generate discoveries from observed values." />}
        </article>
      </section>
    </>}
  </>;
}

function Metric({ label, value, detail, icon: Icon }: { label:string; value:string; detail:string; icon: React.ComponentType<any> }) {
  return <article className="metric"><div className="metric-icon"><Icon size={19}/></div><span>{label}</span><strong>{value}</strong><small>{detail}</small></article>;
}

function Empty({ text }: { text:string }) { return <div className="empty"><Database size={28}/><p>{text}</p></div>; }

function Workspace() {
  const { datasets, loading } = useDatasets();
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [selected, setSelected] = useState<Dataset | null>(null);
  const [preview, setPreview] = useState<{columns:string[]; rows:Record<string,unknown>[]} | null>(null);
  async function upload() {
    if (!file) return;
    setUploading(true);
    const form = new FormData(); form.append("file", file);
    try {
      await api.post("/datasets/upload", form);
      location.reload();
    } catch (e: any) { alert(e.response?.data?.detail || "Upload failed"); }
    finally { setUploading(false); }
  }
  async function openDataset(d: Dataset) {
    setSelected(d);
    const r = await api.get(`/datasets/${d.id}/preview`);
    setPreview(r.data);
  }
  return <>
    <PageHeader eyebrow="Data management" title="Data workspace" />
    <section className="workspace-grid">
      <article className="panel upload-panel">
        <div className="dropzone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); setFile(e.dataTransfer.files[0]); }}>
          <UploadCloud size={34}/><h3>Upload a business dataset</h3><p>CSV, Excel, JSON or Parquet · 100 MB maximum</p>
          <label className="secondary">Choose file<input type="file" accept=".csv,.xlsx,.xls,.json,.parquet" onChange={e => setFile(e.target.files?.[0] || null)}/></label>
          {file && <strong className="file-name">{file.name}</strong>}
          <button className="primary" disabled={!file || uploading} onClick={upload}>{uploading ? "Uploading…" : "Upload dataset"}</button>
        </div>
      </article>
      <article className="panel">
        <div className="panel-head"><div><span>AVAILABLE DATA</span><h2>Datasets</h2></div></div>
        {loading ? <div className="loading-line"/> : datasets.length ? datasets.map(d => <button className="dataset-row" key={d.id} onClick={() => openDataset(d)}><div className="file-icon">CSV</div><div><strong>{d.name}</strong><small>{d.row_count?.toLocaleString()} rows · {d.column_count} columns</small></div></button>) : <Empty text="No datasets uploaded yet." />}
      </article>
    </section>
    {selected && preview && <article className="panel preview-panel"><div className="panel-head"><div><span>DATASET PREVIEW</span><h2>{selected.name}</h2></div></div><div className="table-wrap"><table><thead><tr>{preview.columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{preview.rows.map((row,i) => <tr key={i}>{preview.columns.map(c => <td key={c}>{String(row[c] ?? "—")}</td>)}</tr>)}</tbody></table></div></article>}
  </>;
}

function AnalysisPage() {
  const { datasets } = useDatasets();
  const [selected, setSelected] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<{status:string;progress:number;insights:Insight[];investigation_steps:{agent:string;task:string;status:string}[]} | null>(null);
  async function run() {
    if (!selected) return;
    setRunning(true);
    try { const r = await api.post("/analysis/start", { dataset_id:selected }); const detail = await api.get(`/analysis/${r.data.id}`); setResult(detail.data.result); }
    catch (e:any) { alert(e.response?.data?.detail || "Analysis failed"); }
    finally { setRunning(false); }
  }
  return <>
    <PageHeader eyebrow="AIDIA orchestration" title="Autonomous analysis" action={<button className="primary" disabled={!selected || running} onClick={run}><Play size={16}/>{running ? "Investigating…" : "Start investigation"}</button>} />
    <section className="analysis-grid">
      <article className="panel"><div className="panel-head"><div><span>INVESTIGATION OBJECTIVE</span><h2>Dataset</h2></div></div><select value={selected} onChange={e => setSelected(e.target.value)}><option value="">Select dataset</option>{datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
      {result && <div className="progress-block"><div className="progress-label"><span>Investigation complete</span><b>{result.progress}%</b></div><div className="progress"><span style={{width:`${result.progress}%`}}/></div></div>}
      </article>
      <article className="panel"><div className="panel-head"><div><span>AGENT EXECUTION</span><h2>Investigation timeline</h2></div></div>{result?.investigation_steps ? result.investigation_steps.map((e,i) => <div className="timeline-row" key={i}><span className="timeline-check">✓</span><div><strong>{e.agent}</strong><p>{e.task}</p></div><small>{e.status}</small></div>) : <Empty text="Start an investigation to observe real agent execution." />}</article>
    </section>
  </>;
}

function InsightsPage() {
  const { datasets } = useDatasets();
  const [dataset, setDataset] = useState("");
  const [insights, setInsights] = useState<Insight[]>([]);
  useEffect(() => { api.get("/insights", {params:{dataset_id:dataset || undefined}}).then(r => setInsights(r.data)).catch(() => setInsights([])); }, [dataset]);
  return <>
    <PageHeader eyebrow="Evidence explorer" title="Insights" action={<select value={dataset} onChange={e => setDataset(e.target.value)}><option value="">Latest dataset</option>{datasets.map(d => <option value={d.id} key={d.id}>{d.name}</option>)}</select>} />
    <section className="insight-grid">{insights.map(insight => <article className="insight-card" key={insight.id}><div className="insight-card-head"><span className="domain">{insight.domain}</span><span className={`priority ${insight.priority.toLowerCase()}`}>{insight.priority}</span></div><h2>{insight.title}</h2><p>{insight.description}</p><div className="evidence"><div><span>Evidence</span><b>{Math.round(insight.evidence_strength*100)}%</b></div><div><span>Confidence</span><b>{Math.round(insight.confidence*100)}%</b></div></div><div className="recommendation"><strong>Recommended action</strong><p>{insight.recommendation}</p></div><small>{insight.limitations}</small></article>)}</section>
  </>;
}

function PredictPage() {
  const { datasets } = useDatasets();
  const [dataset, setDataset] = useState("");
  const [target, setTarget] = useState("");
  const [columns, setColumns] = useState<string[]>([]);
  const [result, setResult] = useState<any>(null);
  useEffect(() => {
    if (!dataset) return;
    api.get(`/datasets/${dataset}/preview`).then(r => setColumns(r.data.columns)).catch(() => setColumns([]));
  }, [dataset]);
  async function run() {
    if (!dataset || !target) return;
    try { const r = await api.post("/predictions/run", { dataset_id:dataset, target_column:target, horizon:12 }); setResult(r.data); }
    catch (e:any) { alert(e.response?.data?.detail || "Prediction requires sufficient numeric data"); }
  }
  return <>
    <PageHeader eyebrow="Predictive intelligence" title="Forecast analysis" action={<button className="primary" onClick={run}><Play size={16}/>Run model</button>} />
    <section className="analysis-grid"><article className="panel"><div className="panel-head"><div><span>MODEL CONFIGURATION</span><h2>Target</h2></div></div><label>Dataset</label><select value={dataset} onChange={e=>setDataset(e.target.value)}><option value="">Select dataset</option>{datasets.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select><label>Target column</label><select value={target} onChange={e=>setTarget(e.target.value)}><option value="">Select numeric target</option>{columns.map(c=><option key={c}>{c}</option>)}</select></article>
    <article className="panel"><div className="panel-head"><div><span>VALIDATION</span><h2>Model performance</h2></div></div>{result ? <><div className="metric-grid compact">{Object.entries(result.metrics).map(([k,v])=><Metric key={k} label={k.toUpperCase()} value={typeof v==="number"?v.toFixed(3):"N/A"} detail="Holdout validation" icon={Activity}/>)}</div><div className="recommendation"><strong>Feature importance</strong>{result.feature_importance?.slice(0,5).map((x:any)=><p key={x.feature}>{x.feature}: {Math.round(x.importance*100)}%</p>)}</div></> : <Empty text="Configure a target to train and compare a real model." />}</article></section>
  </>;
}

function SimulatorPage() {
  const { datasets } = useDatasets();
  const [dataset, setDataset] = useState("");
  const [changes, setChanges] = useState<Record<string, number>>({ price: 5, supplier_cost: -8, marketing: 10 });
  const [result, setResult] = useState<any>(null);
  async function run() {
    if (!dataset) return;
    try { const r = await api.post("/simulations/run", { dataset_id:dataset, variable_changes:changes }); setResult(r.data); }
    catch (e:any) { alert(e.response?.data?.detail || "Simulation failed"); }
  }
  return <>
    <PageHeader eyebrow="What-if planning" title="Business impact simulator" action={<button className="primary" onClick={run}><Gauge size={16}/>Run scenario</button>} />
    <section className="simulator-grid"><article className="panel"><div className="panel-head"><div><span>SCENARIO INPUTS</span><h2>Assumptions</h2></div></div><label>Dataset</label><select value={dataset} onChange={e=>setDataset(e.target.value)}><option value="">Select dataset</option>{datasets.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select>{Object.entries(changes).map(([key,value])=><div className="slider-row" key={key}><div><strong>{key.replace("_"," ")}</strong><span>{value}%</span></div><input type="range" min="-30" max="30" value={value} onChange={e=>setChanges({...changes,[key]:Number(e.target.value)})}/></div>)}</article>
    <article className="panel"><div className="panel-head"><div><span>COMPARISON</span><h2>Baseline vs scenario</h2></div></div>{result ? <div className="comparison"><div><span>Baseline variables</span><b>{Object.keys(result.baseline).length}</b></div><div><span>Adjusted variables</span><b>{Object.keys(result.difference).filter(k=>result.difference[k]!==0).length}</b></div><div><span>Uncertainty</span><b>Explicit</b></div><div className="recommendation"><strong>Assumptions</strong>{result.assumptions.map((x:string)=><p key={x}>{x}</p>)}</div></div> : <Empty text="Set assumptions and run an explicit what-if scenario." />}</article></section>
  </>;
}

function ReportsPage() {
  const { datasets } = useDatasets();
  const [dataset, setDataset] = useState("");
  const [generating, setGenerating] = useState(false);
  async function generate() {
    if (!dataset) return;
    setGenerating(true);
    try {
      const r = await api.post("/reports/generate", {dataset_id:dataset});
      const report = await api.get(r.data.download_url, {responseType:"blob"});
      const url = URL.createObjectURL(report.data);
      const link = document.createElement("a"); link.href=url; link.download="autonomiq-report.pdf"; link.click(); URL.revokeObjectURL(url);
    } catch (e:any) { alert(e.response?.data?.detail || "Report generation failed"); }
    finally { setGenerating(false); }
  }
  return <><PageHeader eyebrow="Executive reporting" title="Reports" action={<button className="primary" disabled={!dataset||generating} onClick={generate}><Download size={16}/>{generating?"Generating…":"Generate PDF"}</button>} /><section className="panel report-panel"><div className="panel-head"><div><span>REPORT BUILDER</span><h2>Analytical package</h2></div></div><label>Select dataset</label><select value={dataset} onChange={e=>setDataset(e.target.value)}><option value="">Select dataset</option>{datasets.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select><div className="report-items">{["Dataset overview","Data quality","Important discoveries","Statistical evidence","Recommendations","Limitations"].map(x=><span key={x}>✓ {x}</span>)}</div></section></>;
}

function RootCausePage() {
  return <><PageHeader eyebrow="Causal investigation" title="Root cause investigation"/><section className="analysis-grid"><article className="panel"><div className="panel-head"><div><span>DEVIATION</span><h2>Evidence-first investigation</h2></div></div><Empty text="Run an autonomous analysis to identify data-supported deviations and competing hypotheses."/></article><article className="panel"><div className="panel-head"><div><span>CAUSAL DISCLOSURE</span><h2>Interpretation guardrail</h2></div></div><div className="recommendation"><strong>Correlation is not causation</strong><p>Only explicit causal assumptions, study design and reproducible evidence can support intervention claims.</p></div></article></section></>;
}

function LoginPage() {
  const [email,setEmail]=useState("");
  const [password,setPassword]=useState("");
  const [name,setName]=useState("");
  const [register,setRegister]=useState(false);
  const [error,setError]=useState("");
  const navigate=useNavigate();
  async function submit(e:FormEvent) {
    e.preventDefault(); setError("");
    try { const r=await api.post(register?"/auth/register":"/auth/login",{email,password,name}); localStorage.setItem("autonomiq_token",r.data.access_token); navigate("/"); }
    catch(e:any) { setError(e.response?.data?.detail || "Authentication failed"); }
  }
  return <div className="login-page"><div className="login-brand"><div className="brand-mark large">A</div><h1>AUTONOMIQ</h1><p>Enterprise autonomous decision intelligence</p></div><form className="login-card" onSubmit={submit}><span className="eyebrow">{register?"CREATE WORKSPACE":"WELCOME BACK"}</span><h2>{register?"Start your workspace":"Sign in"}</h2>{register&&<input placeholder="Full name" value={name} onChange={e=>setName(e.target.value)}/>}<input type="email" placeholder="Work email" value={email} onChange={e=>setEmail(e.target.value)} required/><input type="password" placeholder="Password (8+ characters)" value={password} onChange={e=>setPassword(e.target.value)} required/><button className="primary" type="submit">{register?"Create account":"Sign in"}</button>{error&&<p className="error">{error}</p>}<button type="button" className="text-button" onClick={()=>setRegister(!register)}>{register?"Already have an account? Sign in":"New to AUTONOMIQ? Create account"}</button></form></div>;
}

function SettingsPage() { return <><PageHeader eyebrow="Workspace administration" title="Settings"/><section className="panel report-panel"><div className="panel-head"><div><span>SECURITY</span><h2>Authentication status</h2></div></div><div className="report-items"><span>✓ Workspace isolated datasets</span><span>✓ API bearer authentication</span><span>✓ PII and sensitive columns identified during profiling</span><span>✓ External LLM keys kept server-side</span></div></section></>; }

function Protected({children}:{children:React.ReactNode}) {
  return localStorage.getItem("autonomiq_token") ? <Shell>{children}</Shell> : <LoginPage />;
}

export default function App() {
  return <Routes>
    <Route path="/login" element={<LoginPage/>}/>
    <Route path="/" element={<Protected><Overview/></Protected>}/>
    <Route path="/workspace" element={<Protected><Workspace/></Protected>}/>
    <Route path="/analysis" element={<Protected><AnalysisPage/></Protected>}/>
    <Route path="/insights" element={<Protected><InsightsPage/></Protected>}/>
    <Route path="/root-cause" element={<Protected><RootCausePage/></Protected>}/>
    <Route path="/predict" element={<Protected><PredictPage/></Protected>}/>
    <Route path="/simulator" element={<Protected><SimulatorPage/></Protected>}/>
    <Route path="/reports" element={<Protected><ReportsPage/></Protected>}/>
    <Route path="/settings" element={<Protected><SettingsPage/></Protected>}/>
  </Routes>;
}

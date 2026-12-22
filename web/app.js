let current = null;
let busy = false;
let generation = 0;
let answerText = "";
const $ = id => document.getElementById(id);

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
async function api(path, opts = {}) {
  const response = await fetch(path, opts);
  let data;
  try { data = await response.json(); }
  catch { throw Error("Unexpected server response."); }
  if (!response.ok) throw Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data;
}
function friendly(name) {
  return name.replace(/^demo_/, "").replace(/\.pdf$/i, "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}
function status(text, error = false) {
  $("uploadStatus").textContent = text;
  $("uploadStatus").classList.toggle("error", error);
}
function setMode() {
  const selected = document.querySelector("[name=mode]:checked").value;
  $("externalLabel").classList.toggle("hidden", selected !== "llm");
  $("modeBadge").replaceChildren(el("i"), document.createTextNode(selected === "llm" ? " AI assistant mode" : " Local evidence mode"));
}
function setBusy(enabled) {
  busy = enabled;
  $("askBtn").disabled = enabled || !current;
  $("askBtn").replaceChildren(document.createTextNode(enabled ? "Searching…" : "Ask "), el("span", enabled ? "" : "↗"));
  $("fileInput").disabled = enabled;
  document.querySelectorAll(".example-list button").forEach(b => b.disabled = enabled);
}
function clearAnswer() {
  answerText = "";
  $("copyAnswer").disabled = true;
  $("answer").className = "result empty";
  $("answer").textContent = "Ask a question to see an answer and its source references here.";
  $("sources").replaceChildren(el("div", "Relevant passages appear here after you ask a question.", "empty evidence-empty"));
  $("sourceCount").textContent = "0";
}
function showDocument(d) {
  generation++;
  current = d;
  $("docTitle").textContent = d.fictional ? friendly(d.name) + " · Sukuk terms" : friendly(d.name).replace(/-/g, " ").trim();
  $("docSubtitle").textContent = d.name;
  $("docLabel").classList.toggle("hidden", !d.fictional);
  $("stats").replaceChildren(...[[d.pages,"PDF pages"],[d.chunks,"Passages"],[Object.keys(d.fields).length,"Fields"]].map(([v,k]) => {
    const box=el("div","","stat");box.append(el("strong",v),el("span",k));return box;
  }));
  const entries = Object.entries(d.fields);
  $("fields").replaceChildren(...entries.map(([k,v]) => {
    const box=el("div","","term");const value=el("div");
    value.append(el("b",v.value),el("small","p. "+v.page));box.append(el("label",k),value);return box;
  }));
  if (!entries.length) $("fields").append(el("div","No exact label/value pairs found. Try the AI assistant to retrieve evidence from unstructured text.","empty"));
  $("termsPanel").open = false;
  clearAnswer();
}
async function loadExample(name,button) {
  if (busy) return;
  setBusy(true);
  status("Reading demo PDF…");
  try {
    showDocument(await api("/api/examples/"+encodeURIComponent(name),{method:"POST"}));
    document.querySelectorAll(".example-list button").forEach(b => b.classList.toggle("active",b===button));
    status("Demo document indexed.");
  } catch (e) { status(e.message,true); } finally { setBusy(false); }
}
$("fileInput").addEventListener("change",async e => {
  const file = e.target.files[0]; if(!file || busy) return;
  setBusy(true);status("Indexing PDF…");
  const data=new FormData();data.append("file",file);
  try {
    showDocument(await api("/api/upload",{method:"POST",body:data}));
    document.querySelectorAll(".example-list button").forEach(b=>b.classList.remove("active"));
    status("PDF indexed locally.");
  } catch(e){status(e.message,true);} finally {e.target.value="";setBusy(false);}
});
document.querySelector(".upload").addEventListener("keydown",e=>{
  if (e.key==="Enter" || e.key===" ") { e.preventDefault(); if(!busy) $("fileInput").click(); }
});
function updateCount() { $("charCount").textContent = $("question").value.length+" / 400"; }
$("question").addEventListener("input",updateCount);
document.querySelectorAll(".suggest").forEach(b=>b.onclick=()=>{
  $("question").value=b.dataset.question;updateCount();$("question").focus();
});
document.querySelectorAll("[name=mode]").forEach(b=>b.onchange=setMode);
$("copyAnswer").onclick=async()=>{
  if (!answerText) return;
  try { await navigator.clipboard.writeText(answerText); $("copyAnswer").textContent="Copied";setTimeout(()=>$("copyAnswer").textContent="Copy",1400); }
  catch { $("copyAnswer").textContent="Select text to copy"; }
};
$("askForm").onsubmit=async e=>{
  e.preventDefault(); if (!current || busy) return;
  const question=$("question").value.trim(); if(!question)return;
  const mode=document.querySelector("[name=mode]:checked").value;
  if(mode==="llm"&&!$("external").checked){
    $("answer").className="result empty";$("answer").textContent="Confirm excerpt sharing in the sidebar to use the AI assistant.";return;
  }
  const token=generation;
  setBusy(true);
  answerText="";$("copyAnswer").disabled=true;
  $("answer").className="result empty";$("answer").textContent="Searching relevant source passages…";
  $("sources").replaceChildren(el("div","Retrieving evidence…","empty evidence-empty"));$("sourceCount").textContent="0";
  try {
    const r=await api("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({document_id:current.document_id,question,mode,allow_external:$("external").checked})});
    if(token!==generation)return;
    const a=$("answer");a.className="result "+(r.status==="answered"?"answered":"empty");
    const value=el("div",r.answer,"answer-text");value.dir="auto";
    a.replaceChildren(el("div",r.mode==="llm"?"AI response · verify source":r.status==="answered"?"Verified label match":"No verified answer","result-title"),value);
    if(r.citation)a.append(el("div",r.citation,"citation"));
    if(r.warning)a.append(el("div",r.warning,"muted"));
    if(r.status==="answered"){answerText=r.answer+(r.citation?" "+r.citation:"");$("copyAnswer").disabled=false;}
    const hits=r.hits||[];
    $("sourceCount").textContent=hits.length;
    $("sources").replaceChildren(...hits.map((h,i)=>{
      const item=el("div","","source"); const body=el("pre",h.text);body.dir="auto";
      item.append(el("b","Page "+h.page+" · Match "+(i+1)),el("span",h.score.toFixed(3),"score"),body);return item;
    }));
    if(!hits.length)$("sources").append(el("div","No relevant passages.","empty evidence-empty"));
  }catch(err){
    $("answer").className="result empty error";$("answer").textContent=err.message;
    $("sources").replaceChildren(el("div","No response to display.","empty evidence-empty"));
  }finally{setBusy(false);}
};
(async()=>{
  try {
    const data=await api("/api/info");
    $("llmMode").disabled=!data.llm_ready;
    $("llmHelp").textContent=data.llm_ready?"API connection available.": "Optional: configure an API key and model on the server.";
    for(const name of data.examples){
      const b=el("button");b.type="button";b.append(el("span",friendly(name)),el("small","Demo"));b.onclick=()=>loadExample(name,b);$("examples").append(b);
    }
    if(data.examples.length)await loadExample(data.examples[0],$("examples").firstChild);
    const m=await api("/api/metrics");
    if(m.hybrid_tfidf){
      $("metrics").append(el("p",m.questions+" synthetic questions · "+m.answerable+" answerable","muted"));
      for(const [label,value] of [["Word TF-IDF · Hit@3",m.word_tfidf.hit_at_3],["Word + char + aliases",m.hybrid_tfidf.hit_at_3],["Extractive exact match",m.exact_match_answerable]]){
        const row=el("div","","metric");row.append(el("span",label),el("b",(100*value).toFixed(1)+"%"));
        const bar=el("div","","bar");const fill=el("div");fill.style.width=(100*value)+"%";bar.append(fill);
        $("metrics").append(row,bar);
      }
    }
  }catch(e){status(e.message,true);}
})();

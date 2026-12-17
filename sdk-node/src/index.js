const sensitive = new Set(["authorization","cookie","set-cookie","x-api-key","api-key","x-auth-token","password","passwd","token","access_token","refresh_token","api_key","secret","key"]);
function redact(value, fields) {
  if (Array.isArray(value)) return value.map(v=>redact(v,fields));
  if (value && typeof value==="object") return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,fields.has(k.toLowerCase())?"[REDACTED]":redact(v,fields)]));
  return value;
}
function bodyValue(buffer, type, fields) {
  if (!buffer.length) return null;
  if (type.includes("json")) { try { return redact(JSON.parse(buffer.toString("utf8")),fields); } catch { return null; } }
  return type.startsWith("text/") ? buffer.toString("utf8") : null;
}
export function reqursion(options={}) {
  const {apiKey, endpoint="http://localhost:8000/api/v1/recordings", maxBodyBytes=256000, queueSize=100,
    excludedPaths=["/health"], captureBody=true, enabled=true, timeoutMs=2000, redactFields=[], sessionId=null}=options;
  if (!apiKey) throw new Error("apiKey is required");
  const fields=new Set([...sensitive,...redactFields.map(x=>x.toLowerCase())]);
  const queue=[]; let sending=false;
  async function drain() {
    if (sending) return;
    sending=true;
    try {
      while(queue.length) {
        const item=queue.shift();
        try { await fetch(endpoint,{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+apiKey},
          body:JSON.stringify(item),signal:AbortSignal.timeout(timeoutMs)}); } catch {}
      }
    } finally {sending=false;}
  }
  return function middleware(req,res,next) {
    const original=req.originalUrl || req.url;
    let parsed;
    try { parsed=new URL(original,"http://localhost"); } catch { return next(); }
    if(!enabled || excludedPaths.includes(parsed.pathname)) return next();
    const start=performance.now(), started_at=new Date().toISOString();
    const chunks=[]; let size=0, over=false;
    // Observe the response writes without changing the stream delivered to the client.
    const write=res.write, end=res.end;
    function collect(chunk,encoding) {
      if(!captureBody || !chunk || over)return;
      try {
        const b=Buffer.isBuffer(chunk)?chunk:Buffer.from(chunk,typeof encoding==="string"?encoding:undefined);
        size+=b.length; if(size>maxBodyBytes){over=true;chunks.length=0;} else chunks.push(b);
      } catch { over=true; chunks.length=0; }
    }
    res.write=function(chunk,encoding,...rest){collect(chunk,encoding);return write.call(this,chunk,encoding,...rest);};
    res.end=function(chunk,encoding,...rest){collect(chunk,encoding);return end.call(this,chunk,encoding,...rest);};
    res.once("finish",()=>{
      try {
        if(over || queue.length>=queueSize || (res.getHeader("content-type")||"").toString().includes("text/event-stream"))return;
        const headers=redact(req.headers,fields), response_headers=redact(res.getHeaders(),fields);
        const query_params={};
        const safeQuery=new URLSearchParams();
        for(const [k,v] of parsed.searchParams){const safe=fields.has(k.toLowerCase())?"[REDACTED]":v;safeQuery.append(k,safe);(query_params[k]??=[]).push(safe);}
        parsed.search=safeQuery.toString();
        const host=req.get("host") || "localhost";
        const request_body=captureBody && req.body!==undefined && Buffer.byteLength(JSON.stringify(req.body))<=maxBodyBytes ? redact(req.body,fields) : null;
        queue.push({method:req.method,url:req.protocol+"://"+host+parsed.pathname+parsed.search,query_params,
          request_headers:headers,request_body,response_status:res.statusCode,response_headers,
          response_body:captureBody?bodyValue(Buffer.concat(chunks),String(res.getHeader("content-type")||""),fields):null,
          started_at,duration_ms:Math.round(performance.now()-start),session_id:typeof sessionId==="function"?sessionId(req):sessionId});
        void drain();
      } catch {}
    });
    next();
  };
}

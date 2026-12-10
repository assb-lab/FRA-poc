// 08_job_status.js - status (and the tail of the log) of an autorouting / autolayout job.
// args: { jobId, logTail: <lines> }
const A = __CLI__.args || {};
const st = await eda.pcb_Document.getAutoJobStatus(A.jobId);
let log = null;
try {
  const l = await eda.pcb_Document.getAutoJobLog(A.jobId);
  const lines = Array.isArray(l && l.logs) ? l.logs.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))) : [JSON.stringify(l)];
  log = lines.slice(-(A.logTail || 15));
} catch (e) {
  log = 'log: ' + e.message;
}
return { status: st, log };

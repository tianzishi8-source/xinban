// 从页面里找出要翻译的中文界面文字（不含经文和词汇数据）。输出 strings.json：[{k, pat, files}]
const fs=require("fs"),acorn=require("acorn");
const CJK=/[㐀-鿿]/;
const out=new Map();
function add(t,file,pat){t=t.replace(/\s+/g," ").trim();if(!CJK.test(t))return;if(t.length>300)return;
  const e=out.get(t)||{k:t,pat:!!pat,files:new Set()};e.files.add(file);out.set(t,e)}
function segs(html,file,pat){ // 按标签切开，每段是一个文字节点；属性里的中文单独收
  for(const m of html.matchAll(/(placeholder|title|aria-label|alt)=\\?["']([^"'\\]*)\\?["']/g))add(m[2],file,pat&&/\{\d+\}/.test(m[2]));
  for(let part of html.replace(/<[^>]*>/g,"\u0002").split("\u0002")){
    part=part.replace(/&nbsp;/g," ").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&");
    // 每段里的占位符重新从 0 编号
    let i=0;const map={};part=part.replace(/\{(\d+)\}/g,(_,n)=>`{${map[n]??(map[n]=i++)}}`);
    add(part,file,/\{\d+\}/.test(part))}}
function walk(n,f){if(!n||typeof n.type!=="string")return;f(n);for(const k in n){const v=n[k];if(Array.isArray(v))v.forEach(x=>walk(x,f));else if(v&&typeof v.type==="string")walk(v,f)}}
for(const file of process.argv.slice(2)){
  const src=fs.readFileSync(file,"utf8");
  const html=src.replace(/<script[\s\S]*?<\/script>/g,"").replace(/<style[\s\S]*?<\/style>/g,"");
  segs(html,file,false);
  for(const m of src.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)){
    const code=m[1].split("\n").map(l=>l.length>5000?"":l).join("\n");
    let ast;try{ast=acorn.parse(code,{ecmaVersion:"latest",sourceType:"script"})}catch(e){console.error(file,"parse error",e.message);continue}
    walk(ast,n=>{
      if(n.type==="Literal"&&typeof n.value==="string"&&CJK.test(n.value))segs(n.value,file,false);
      if(n.type==="TemplateLiteral"){let s="";n.quasis.forEach((q,i)=>{s+=q.value.cooked;if(i<n.expressions.length)s+=`{${i}}`});if(CJK.test(s))segs(s,file,true)}})}}
const L=[...out.values()].map(e=>({k:e.k,pat:e.pat,files:[...e.files].map(f=>f.split("/").pop())}));
fs.writeFileSync("strings.json",JSON.stringify(L,null,0));
console.log("total",L.length,"patterns",L.filter(x=>x.pat).length,"chars",L.reduce((a,x)=>a+x.k.length,0));

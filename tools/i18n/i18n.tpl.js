/* 界面中英切换（游戏页和带领者后台共用）。
   界面语言单独设置（右上角 CN/EN）：localStorage 的 xb-ui 是 "en" 时，把页面上的中文界面文字换成英文；
   之后新出现的文字（提示、弹窗内容、成绩等）也会自动换。切回中文时还原。
   经文、用户名字、输入框里的内容不翻译。词表由 tools 从页面里自动找出中文后翻译生成。 */
(function(){
"use strict";
var D=__DICT__;
var P=__PATS__.map(function(p){return [new RegExp(p[0]),p[1]]});
var CJK=/[㐀-鿿]/,SKIP="script,style,textarea,input,[data-noi18n],.opt,button.tile,span.tile,.vbig,.readit,#rvVerse,#mVerse,.qtext,.wbody";
var ON=false,T=new WeakMap(),A=new WeakMap(),ATTRS=["placeholder","title","aria-label"];
function lang(){try{return JSON.parse(localStorage.getItem("xb-ui"))==="en"?"en":"zh"}catch(e){return "zh"}}
function word(s){var v=D[s];return v===undefined?s:v}
function base(c){var e=D[c];if(e!==undefined)return e;for(var i=0;i<P.length;i++){var r=c.match(P[i][0]);if(r)return P[i][1].replace(/\{(\d+)\}/g,function(_,n){return word(r[+n+1])})}return null}
/* 整段找不到时，按句号切开，从左到右尽量拼最长的能翻的几句 */
function bySentence(c){var ps=c.split(/(?<=[。！？])/).map(function(x){return x.trim()}).filter(Boolean);if(ps.length<2)return null;var out=[],i=0;
  while(i<ps.length){var hit=null;for(var j=ps.length;j>i;j--){var t=base(ps.slice(i,j).join(""));if(t!==null){hit=t;i=j;break}}if(hit===null)return null;out.push(hit)}return out.join(" ")}
function tr(s){if(!s||!CJK.test(s))return null;var m=s.match(/^(\s*)([\s\S]*?)(\s*)$/),c=m[2].replace(/\s+/g," ");if(!c)return null;
  var e=base(c);if(e===null)e=bySentence(c);return e===null?null:m[1]+e+m[3]}
function skip(el){return !el||(el.closest&&el.closest(SKIP))}
function doText(n){var cur=n.nodeValue,o=T.get(n);if(o&&o.en===cur)return;if(skip(n.parentElement))return;var t=tr(cur);if(t!==null){T.set(n,{zh:cur,en:t});n.nodeValue=t}}
function doAttrs(el){if(skip(el)&&el.tagName!=="INPUT"&&el.tagName!=="TEXTAREA")return;var o=A.get(el)||{};
  for(var i=0;i<ATTRS.length;i++){var a=ATTRS[i],v=el.getAttribute(a);if(v==null||(o[a]&&o[a].en===v))continue;var t=tr(v);if(t!==null){o[a]={zh:v,en:t};el.setAttribute(a,t)}}A.set(el,o)}
function walk(root){if(root.nodeType===3){doText(root);return}if(root.nodeType!==1)return;
  var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT),n;while((n=w.nextNode()))doText(n);
  doAttrs(root);var els=root.querySelectorAll("[placeholder],[title],[aria-label]");for(var i=0;i<els.length;i++)doAttrs(els[i])}
function undo(){var w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),n;while((n=w.nextNode())){var o=T.get(n);if(o&&n.nodeValue===o.en)n.nodeValue=o.zh}
  var els=document.querySelectorAll("[placeholder],[title],[aria-label]");for(var i=0;i<els.length;i++){var oa=A.get(els[i]);if(!oa)continue;for(var a in oa)if(els[i].getAttribute(a)===oa[a].en)els[i].setAttribute(a,oa[a].zh)}}
var mo=new MutationObserver(function(ms){if(!ON)return;for(var i=0;i<ms.length;i++){var m=ms[i];
  if(m.type==="characterData")doText(m.target);else if(m.type==="attributes")doAttrs(m.target);else for(var j=0;j<m.addedNodes.length;j++)walk(m.addedNodes[j])}});
var TITLE=null;
function set(l){ON=l==="en";document.documentElement.lang=ON?"en":"zh-CN";if(TITLE===null)TITLE=document.title;
  if(ON){walk(document.body);var t=tr(TITLE);document.title=t||TITLE}else{undo();document.title=TITLE}}
/* 弹窗（确认框、提示框）里的文字也翻 */
["confirm","alert"].forEach(function(f){var o=window[f];window[f]=function(m){return o.call(window,ON&&tr(String(m))||m)}});
window.XB_I18N={set:set,t:function(s){return ON&&tr(s)||s},lang:lang};
function start(){mo.observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:ATTRS});set(lang())}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();

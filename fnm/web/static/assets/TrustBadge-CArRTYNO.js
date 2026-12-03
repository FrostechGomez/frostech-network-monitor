import{y as c,o as s,h as p,c as u,K as l,q as d,f as m,u as a,t as r,J as h,N as n}from"./index-DYbGF2Ys.js";import{S as f}from"./shield-question-mark-C6j_0b3u.js";import{a as g,S as x}from"./icons-BVG8Qpg8.js";/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const w=c("chevron-right",[["path",{d:"m9 18 6-6-6-6",key:"mthhwq"}]]),k=["title"],B={__name:"TrustBadge",props:{trust:{type:String,default:"pending"}},setup(t){const e=t,o=n(()=>({approved:"text-ok",suspicious:"text-bad",pending:"text-warn"})[e.trust]),i=n(()=>({approved:x,suspicious:g,pending:f})[e.trust]);return(v,S)=>(s(),p("span",{class:h(["inline-flex items-center gap-1.5 text-[12.5px] font-medium whitespace-nowrap",o.value]),title:a(r)("trust."+t.trust)},[(s(),u(l(i.value),{size:14,"aria-hidden":"true"})),d(m(a(r)("trust."+t.trust)),1)],10,k))}};export{w as C,B as _};

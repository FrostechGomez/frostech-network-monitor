import{y as c,o as s,h as u,c as p,K as l,q as d,f as h,u as a,t as n,J as m,N as r}from"./index-htSM97c9.js";import{a as g,b as x,S as f}from"./icons-CLLuqM_G.js";/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const _=c("chevron-right",[["path",{d:"m9 18 6-6-6-6",key:"mthhwq"}]]),k=["title"],w={__name:"TrustBadge",props:{trust:{type:String,default:"pending"}},setup(t){const e=t,o=r(()=>({approved:"text-ok",suspicious:"text-bad",pending:"text-warn"})[e.trust]),i=r(()=>({approved:f,suspicious:x,pending:g})[e.trust]);return(v,S)=>(s(),u("span",{class:m(["inline-flex items-center gap-1.5 text-[12.5px] font-medium whitespace-nowrap",o.value]),title:a(n)("trust."+t.trust)},[(s(),p(l(i.value),{size:14,"aria-hidden":"true"})),d(h(a(n)("trust."+t.trust)),1)],10,k))}};export{_ as C,w as _};

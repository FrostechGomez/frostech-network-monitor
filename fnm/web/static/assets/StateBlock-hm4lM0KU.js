import{z as t,o as a,h as l,c,p as r,A as i,d as p,f as d,y as m,K as k}from"./index-DP4ZJ4a5.js";/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const u=t("inbox",[["polyline",{points:"22 12 16 12 14 15 10 15 8 12 2 12",key:"o97t9d"}],["path",{d:"M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z",key:"oot6mr"}]]);/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const y=t("loader-circle",[["path",{d:"M21 12a9 9 0 1 1-6.219-8.56",key:"13zald"}]]);/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const h=t("triangle-alert",[["path",{d:"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",key:"wmoenq"}],["path",{d:"M12 9v4",key:"juzpu7"}],["path",{d:"M12 17h.01",key:"p32p05"}]]),x={class:"flex flex-col items-center justify-center text-center gap-3 py-12 px-4",role:"status"},g={class:"text-[13px] text-ink-2 max-w-sm"},z={__name:"StateBlock",props:{kind:{type:String,default:"empty"},message:String},setup(e){const s=e,o=k(()=>({loading:y,error:h,empty:u})[s.kind]);return(n,f)=>(a(),l("div",x,[(a(),c(i(o.value),{size:22,class:r(["text-ink-3",e.kind==="loading"?"pulse":""]),"aria-hidden":"true"},null,8,["class"])),p("p",g,d(e.message),1),m(n.$slots,"default")]))}};export{h as T,z as _};

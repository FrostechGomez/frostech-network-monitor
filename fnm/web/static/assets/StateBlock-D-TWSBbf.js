import{y as t,o as a,h as r,c as l,J as i,K as c,d,f as p,x as m,N as k}from"./index-DcTJMyVR.js";/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const y=t("inbox",[["polyline",{points:"22 12 16 12 14 15 10 15 8 12 2 12",key:"o97t9d"}],["path",{d:"M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z",key:"oot6mr"}]]);/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const h=t("loader-circle",[["path",{d:"M21 12a9 9 0 1 1-6.219-8.56",key:"13zald"}]]);/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const u=t("triangle-alert",[["path",{d:"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",key:"wmoenq"}],["path",{d:"M12 9v4",key:"juzpu7"}],["path",{d:"M12 17h.01",key:"p32p05"}]]),x=["role"],g={class:"text-[13.5px] text-ink-2 max-w-sm"},z={__name:"StateBlock",props:{kind:{type:String,default:"empty"},message:String},setup(e){const s=e,n=k(()=>({loading:h,error:u,empty:y})[s.kind]);return(o,f)=>(a(),r("div",{class:"flex flex-col items-center justify-center text-center gap-3 py-14 px-4",role:e.kind==="error"?"alert":"status"},[(a(),l(c(n.value),{size:20,"stroke-width":1.75,class:i([e.kind==="error"?"text-bad":"text-ink-3",e.kind==="loading"?"animate-spin":""]),"aria-hidden":"true"},null,8,["class"])),d("p",g,p(e.message),1),m(o.$slots,"default")],8,x))}};export{h as L,u as T,z as _};

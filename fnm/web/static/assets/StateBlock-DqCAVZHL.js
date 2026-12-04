import{x as s,o as a,h as o,c as l,E as c,D as i,i as d,d as m,f as p,q as k,J as u}from"./index-DNeUokCx.js";/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const h=s("loader-circle",[["path",{d:"M21 12a9 9 0 1 1-6.219-8.56",key:"13zald"}]]);/**
 * @license lucide-vue-next v1.0.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const x=s("triangle-alert",[["path",{d:"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",key:"wmoenq"}],["path",{d:"M12 9v4",key:"juzpu7"}],["path",{d:"M12 17h.01",key:"p32p05"}]]),y=["role"],g={class:"text-[13.5px] text-ink-2 max-w-sm"},B={__name:"StateBlock",props:{kind:{type:String,default:"empty"},message:String},setup(e){const r=e,t=u(()=>({loading:h,error:x})[r.kind]);return(n,f)=>(a(),o("div",{class:"flex flex-col items-center justify-center text-center gap-3 py-12 px-4",role:e.kind==="error"?"alert":"status"},[t.value?(a(),l(i(t.value),{key:0,size:18,"stroke-width":1.75,class:c([e.kind==="error"?"text-bad":"text-ink-3",e.kind==="loading"?"animate-spin":""]),"aria-hidden":"true"},null,8,["class"])):d("",!0),m("p",g,p(e.message),1),k(n.$slots,"default")],8,y))}};export{h as L,x as T,B as _};

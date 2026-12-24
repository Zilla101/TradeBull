const {setup,gate,target,cooldown,finish,trail}=require('./logic.cjs'),eq=require('assert/strict').equal
for(const b of [0,1]){
 let args=b?[1,99,102.4,97,102,99,102,104,105,3,45,110,98,0.8]:[0,100.2,101.4,99.6,101.2,100,100.7,100,99.9,2,62,108,95,0.9]
 let [_,o,h,l,c,p,f,s,y,a,r,u,v,w]=args
 eq(setup(...args),1);eq(setup(b,200-o,200-l,200-h,200-c,200-p,200-f,200-s,200-y,a,100-r,200-v,200-u,w),-1)
 args[13]-=.0001;eq(setup(...args),0)
 let g=(age,ask=c+.1,cl=c,top=u)=>gate(b,1,c,ask,cl,a,top,v,.01,age,target(b,a,ask-c+.01))
 eq(g(9999),0);eq(g(10000),1);eq(g(-1),1);eq(g(0,c-1),1);eq(g(0,c+.1,c+1),2);eq(g(0,c+1),3);eq(g(0,c+.1,c,c),4)
 eq(target(b,500,0),b?120:5)
 for(let d of [-1,1]){
 let end=b?300000:420000,F=(n,t)=>finish(b,d,100+n*d,100-d,100+d,t)
 eq(F(0,end-1),0);eq(F(0,end),3);eq(F(-1,end),1);eq(F(1,end),2)
 eq(trail(b,d,1,2,100,100-d,.1,.01),100-d)
 eq(trail(b,d,2,2,100,100-d,.1,.01),100+.1*d)
 eq(trail(b,d,2,2,100,100+d,.1,.01),100+d)
 }
}
eq(cooldown(2),0);eq(cooldown(3),1800);console.log('Boundary cases passed')


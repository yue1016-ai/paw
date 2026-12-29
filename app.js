
const menu=[{id:1,n:'犬犬基礎洗澡',c:'犬美容',p:500,d:'溫和清潔、吹乾與基礎梳毛。',img:'bath.webp',e:'🐶'},{id:2,n:'犬犬全套美容',c:'犬美容',p:1100,d:'洗澡、修剪造型與基礎護理。',img:'trim.webp',e:'🐩'},{id:3,n:'貓咪基礎洗護',c:'貓美容',p:900,d:'依貓咪適應情況提供溫和洗護。',img:'cat-bath.webp',e:'🐱'},{id:4,n:'貓咪梳毛護理',c:'貓美容',p:450,d:'梳理浮毛，依毛況調整服務。',img:'cat.webp',e:'🐈'},{id:5,n:'指甲修剪',c:'加購護理',p:150,d:'依寵物狀況進行指甲修整。',img:'nails.webp',e:'🐾'},{id:6,n:'深層毛髮護理',c:'加購護理',p:350,d:'依毛質選擇適合的保濕護毛方式。',img:'coat-care.webp',e:'🫧'}];let cart={},promo='',category='全部';try{promo=localStorage.getItem('pawSpaPromo')||''}catch{}try{let saved=JSON.parse(localStorage.getItem('pawSpaCart')||'{}');for(let m of menu){if(Number.isInteger(saved[m.id])&&saved[m.id]>0)cart[m.id]=Math.min(99,saved[m.id])}}catch{}const $=id=>document.getElementById(id),money=n=>'NT$ '+n.toLocaleString('zh-TW');let timer;function toast(t){$('toast').textContent=t;$('toast').style.display='block';clearTimeout(timer);timer=setTimeout(()=>$('toast').style.display='none',2400)}function renderMenu(){ $('filters').innerHTML=['全部','犬美容','貓美容','加購護理'].map(c=>`<button class="filter ${c===category?'active':''}" onclick="category='${c}';renderMenu()">${c}</button>`).join('');$('items').innerHTML=menu.filter(m=>category==='全部'||m.c===category).map(m=>`<article class="item"><div class="photo">${m.e}<img loading="lazy" alt="${m.n}（AI服務示意）" src="images/${m.img}" width="1448" height="1086" decoding="async" onerror="this.closest('.photo').classList.add('image-missing');this.remove()"></div><div class="itembody"><h3>${m.n}</h3><p>${m.d}</p><div class="pricebar"><span class="price">${money(m.p)}</span><button class="btn" onclick="change(${m.id},1);toast('已加入預約清單')">＋ 加入</button></div></div></article>`).join('')}
function change(id,delta){cart[id]=Math.min(99,(cart[id]||0)+delta);if(cart[id]<=0)delete cart[id];try{localStorage.setItem('pawSpaCart',JSON.stringify(cart))}catch{}renderCart()}
function calculate(){let sub=0,coffees=[],desserts=0;for(let m of menu){let q=cart[m.id]||0;sub+=q*m.p;if(m.c==='犬美容')for(let i=0;i<q;i++)coffees.push(m.p);if(m.c==='加購護理')desserts+=q}let off=0;if(promo==='PAW100'&&sub>=1000)off=100;if(promo==='DOG20'&&coffees.length>=2){coffees.sort((a,b)=>b-a);off=Math.round(coffees[1]*.2)}if(promo==='CARE100'&&menu.some(m=>cart[m.id]&&m.c!=='加購護理')&&desserts)off=100;return {sub,off,total:sub-off}}
function renderCart(){let lines=menu.filter(m=>cart[m.id]);$('count').textContent=Object.values(cart).reduce((a,b)=>a+b,0);$('cartitems').innerHTML=lines.length?lines.map(m=>`<div class="cartline"><div><strong>${m.n}</strong><div class="muted">${money(m.p*cart[m.id])}</div></div><div class="qty"><button aria-label="減少${m.n}" onclick="change(${m.id},-1)">−</button>${cart[m.id]}<button aria-label="增加${m.n}" onclick="change(${m.id},1)">＋</button></div></div>`).join(''):'<p class="muted">預約清單目前是空的，先挑選喜歡的美容服務吧！</p>';let s=calculate();$('subtotal').textContent=money(s.sub);$('discount').textContent='− '+money(s.off);$('total').textContent=money(s.total);$('promostatus').textContent=promo?(s.off?'已套用 '+promo:'已選擇 '+promo+'，尚未達到優惠條件'):''}
function openCart(){$('receipt').classList.add('hidden');$('summary').classList.remove('hidden');$('cartitems').classList.remove('hidden');$('drawer').classList.add('show');$('overlay').classList.add('show');document.body.style.overflow='hidden';renderCart()}function closeCart(){$('drawer').classList.remove('show');$('overlay').classList.remove('show');document.body.style.overflow=''}function choosePromo(code){$('promo').value=code;applyPromo();openCart()}function applyPromo(){let code=$('promo').value.trim().toUpperCase();if(!['','PAW100','DOG20','CARE100'].includes(code)){toast('優惠代碼無效');return}promo=code;try{localStorage.setItem('pawSpaPromo',promo)}catch{}renderCart()}$('orderform').addEventListener('submit',async e=>{
 e.preventDefault();
 if(!Object.keys(cart).length){toast('請先加入美容服務');return}
 if(menu.some(m=>cart[m.id]&&((m.c==='犬美容'&&$('type').value==='貓咪')||(m.c==='貓美容'&&$('type').value==='狗狗')))){toast('請選擇符合寵物種類的服務');return}
 if($('date').value<localToday()){toast('請選擇今天或之後的日期');return}
 if(location.protocol==='file:'){toast('請先執行 start.bat 或 python server.py，再從本機網址預約');return}
 const submit=e.submitter||$('orderform').querySelector('button[type=submit]');
 const payload={cart:{...cart},promo,customer:$('customer').value.trim(),type:$('type').value,petname:$('petname').value.trim(),weight:$('weight').value.trim(),phone:$('phone').value.trim(),date:$('date').value,time:$('time').value,note:$('note').value.trim()};
 if(!payload.customer){toast('請輸入姓名');return}
 submit.disabled=true;
 try{
  const r=await fetch('/api/orders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  let result;try{result=await r.json()}catch{throw Error('請使用 server.py 啟動網站，預約才會儲存。')}
  if(!r.ok)throw Error(result.error||'預約未成功');
  const receipt=$('receipt');receipt.replaceChildren();
  const h=document.createElement('h2');h.textContent='預約已送出';
  const p=document.createElement('div');p.className='receipt';
  p.textContent=['預約編號：'+result.id,'狀態：'+result.status,'毛孩：'+payload.petname,'希望時段：'+payload.date+' '+payload.time,'',...menu.filter(m=>payload.cart[m.id]).map(m=>m.n+' × '+payload.cart[m.id]),'','優惠折抵：'+money(result.discount),'預約合計：'+money(result.total),'','已儲存至店家後台，待店家確認。此為本機展示，不含真實付款。'].join('\n');
  const b=document.createElement('button');b.className='btn';b.textContent='返回服務';b.onclick=closeCart;
  receipt.append(h,p,b);receipt.classList.remove('hidden');$('summary').classList.add('hidden');$('cartitems').classList.add('hidden');cart={};promo='';$('promo').value='';$('orderform').reset();try{localStorage.removeItem('pawSpaCart');localStorage.removeItem('pawSpaPromo')}catch{}renderCart()
 }catch(err){toast(err.message||'預約儲存失敗，請重試。')}finally{submit.disabled=false}
});document.addEventListener('keydown',e=>{if(e.key==='Escape')closeCart()});function localToday(){let d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}$('date').min=localToday();$('promo').value=promo;if($('items'))renderMenu();renderCart();
// Gallery lightbox only runs on the gallery page.
const photoDialog=document.getElementById('photo-dialog');
if(photoDialog){
 const preview=document.getElementById('photo-preview'),title=document.getElementById('photo-title');
 document.querySelectorAll('.gallery-photo-button').forEach(btn=>btn.addEventListener('click',()=>{
   const img=btn.querySelector('img');preview.src=img.src;preview.alt=img.alt;title.textContent=img.alt;photoDialog.showModal();
 }));
 photoDialog.querySelector('.photo-close').addEventListener('click',()=>photoDialog.close());
 photoDialog.addEventListener('click',e=>{if(e.target===photoDialog)photoDialog.close()});
}

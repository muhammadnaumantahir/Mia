import React,{useState} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'
type Msg={role:'user'|'assistant',content:string}
function Mia(){
 const [chats,set]=useState<Msg[][]>([[]]),[id,select]=useState(0)
 const [draft,edit]=useState(''),[model,pick]=useState('qwen3:4b')
 const [busy,wait]=useState(false),[error,warn]=useState(''),[settings,toggle]=useState(false)
 const messages=chats[id]
 function open(i:number){select(i);edit('');warn('');toggle(false)}
 async function send(){
  if(busy||!draft.trim())return
  const next:Msg[]=[...messages,{role:'user',content:draft.trim()}]
  wait(true);warn('')
  try{
   const response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model,messages:next.slice(-20)})})
   if(!response.ok)throw Error()
   const {content}=await response.json()
   set(chats.map((c,i)=>i===id?[...next,{role:'assistant',content}]:c));edit('')
  }catch{warn('Could not reach Mia. Check the backend, Ollama and model in Settings.')}
  finally{wait(false)}
 }
 return <><aside><h2><b>M</b>ia</h2>
 <button disabled={busy} onClick={()=>{if(messages.length){set([...chats,[]]);open(chats.length)}else open(id)}}>＋　New chat</button>
 <small>RECENT CHATS</small>
 {chats.map((c,i)=>c.length>0&&<button disabled={busy} key={i} aria-current={id===i} onClick={()=>open(i)}>{c[0].content}</button>)}
 <button disabled={busy} style={{marginTop:'auto'}} onClick={()=>toggle(!settings)}>⚙　Settings</button></aside>
 <main><header>{settings?'Settings':'Chat'}<span>Ollama · {model}</span></header>
 {settings?<section><label>Installed model <input value={model} onChange={e=>pick(e.target.value)}/></label><button onClick={()=>toggle(false)}>Back to chat</button></section>:
 <><article>{!messages.length&&<section><div className="orb"/><h1>How can I help?</h1></section>}
 {messages.map((m,i)=><p key={i}><b>{m.role==='user'?'You':'Mia'}</b>{m.content}</p>)}
 {busy&&<p role="status">Thinking…</p>}{error&&<p role="alert">{error}</p>}
 <div ref={el=>{el?.scrollIntoView({block:'nearest'})}}/></article>
 <form onSubmit={e=>{e.preventDefault();send()}}><textarea disabled={busy} maxLength={16000} placeholder="Message Mia" value={draft} onChange={e=>edit(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send()}}}/><button disabled={busy||!draft.trim()} aria-label="Send">↑</button></form></>}</main></>
}
createRoot(document.getElementById('root')!).render(<Mia/>)

import React, {useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {MetalFx, MetalText, MetalBadge, useMetalBend, useMetalTextReflection, isMetalFxSupported} from 'metal-fx'

function Ring({children, label}) {
  const ref = useRef(null)
  useMetalBend(ref)
  return <MetalFx preset="chromatic" theme="dark" variant="circle" innerShadow ref={ref} reflectionTargets={[label]}>
    {children}
  </MetalFx>
}

function Actions({animated}) {
  const label = useRef(null)
  const game = <button className="gameLink" onClick={() => window.go(7)}>
    <svg width="20" height="20" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.7" aria-hidden="true">
      <path d="M7 6H17Q20 6 21 12L22 18Q21 21 16 16H8Q3 21 2 18L3 12Q4 6 7 6ZM6 11H10M8 9V13M15 11H16M18 9H19"/>
    </svg>Gaming Center
  </button>
  const insights = <button className="insightLink" aria-label="Nova insights" title="Nova insights" onClick={() => window.go(10)}>
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M12 2L15 9L22 12L15 15L12 22L9 15L2 12L9 9Z"/></svg>
  </button>
  return <>
    {animated ? <MetalFx preset="chromatic" strength={1} theme="dark">{game}</MetalFx> : game}
    {animated ? <Ring label={label}>{insights}</Ring> : insights}
    {animated ? <Reflection target={label}/> : <span>Insights</span>}
  </>
}

function Reflection({target}) {
  useMetalTextReflection(target)
  return <span ref={target}>Insights</span>
}

const title = createRoot(document.getElementById('metalTitle'))
const actions = createRoot(document.getElementById('metalActions'))
const motion = matchMedia('(prefers-reduced-motion: reduce)')
const hero = document.getElementById('hero')
let last
function refresh() {
  const animated = !document.hidden && !hero.hidden && !motion.matches &&
    !document.body.classList.contains('still') && isMetalFxSupported()
  if (last === animated) return
  last = animated
  title.render(animated ? <>
    <MetalText font="600 15px/1.2 Segoe UI, sans-serif" color="#E2E2E2" theme="dark">System overview</MetalText>
    <MetalBadge theme="dark">V7</MetalBadge>
  </> : <>System overview · V7</>)
  actions.render(<Actions animated={animated}/>)
}
const observer = new MutationObserver(refresh)
observer.observe(hero,{attributes:true,attributeFilter:['hidden']})
observer.observe(document.body,{attributes:true,attributeFilter:['class']})
document.addEventListener('visibilitychange', refresh)
motion.addEventListener('change',refresh)
refresh()

// Keep one live ring across all 20 buttons, even on low-memory GPUs.
const nav = document.querySelector('#nav')
const buttons = [...nav.querySelectorAll('button')]
const layer = document.createElement('span')
layer.className = 'metalLayer'
layer.setAttribute('aria-hidden','true')
const live = createRoot(layer)
let hover, focus, mounted = false
function illuminate(){
  const target = hover || focus || nav.querySelector('.on')
  if (!target || motion.matches || document.hidden || document.body.classList.contains('still') || !isMetalFxSupported()) {
    if (mounted) live.render(null)
    mounted = false
    layer.remove()
    return
  }
  if (layer.parentElement !== target) target.append(layer)
  if (!mounted){
    mounted = true
    live.render(<MetalFx preset="chromatic" strength={1} innerShadow theme="dark" glowGain={0.6}>
      <span className="outlineShape"/>
    </MetalFx>)
  }
}
const gestures = {
  Dashboard: ['scale(.76)','scale(1.14)'],
  Performance: ['scaleY(1.35)'],
  Hardware: ['perspective(50px) rotateX(55deg)'],
  'Battery health': ['scaleX(1.16)'],
  Storage: ['translateY(-3px)','translateY(2px)'],
  Cleanup: ['rotate(-30deg)','rotate(28deg)','rotate(-16deg)'],
  Applications: ['scaleY(.3)','scaleY(1.12)'],
  'Gaming Center': ['rotate(-15deg)','rotate(16deg)','rotate(-9deg)'],
  'Task Manager+': ['scaleY(.55)','scaleY(1.22)'],
  Thermals: ['translateY(-4px) scale(1.15)'],
  'Nova insights': ['rotate(90deg) scale(1.32)','rotate(180deg)'],
  Preferences: ['translateX(4px)','translateX(-3px)'],
  'Screen time': ['rotate(360deg)'],
  Toolbox: ['translateY(-4px) rotate(8deg)','translateY(1px)'],
  Privacy: ['scale(.86)','scale(1.14)'],
  'Race telemetry': ['rotate(-25deg)','rotate(30deg)'],
  '3D laptop': ['rotateY(180deg)','rotateY(360deg)'],
  'My profile': ['translateY(-2px) scale(1.15)'],
  'Files & capture': ['rotate(-12deg) scale(1.1)'],
  Automations: ['translate(2px,-3px)','translate(-1px,1px)']
}
function animateIcon(b){
  if(motion.matches || document.body.classList.contains('still'))return
  const icon=b.querySelector('svg'), path=icon.querySelector('path')
  const key=b.title, transforms=['none',...gestures[key]]
  if(!['Screen time','3D laptop','Nova insights'].includes(key))transforms.push('none')
  for(const a of icon.getAnimations({subtree:true}))a.cancel()
  icon.animate({transform:transforms},{duration:610,easing:'ease-in-out'})
  if(['Performance','Battery health','Task Manager+','Privacy','Files & capture','Automations'].includes(key)){
    const n=path.getTotalLength()
    path.animate([{strokeDasharray:n,strokeDashoffset:n},{strokeDasharray:n,strokeDashoffset:0}],{duration:540})
  }
  const tint={'Battery health':'#62ff98',Thermals:'#ff755d','Race telemetry':'#ffaf54',Automations:'#ffeb70'}[key]
  if(tint)icon.animate({color:[tint,getComputedStyle(icon).color]},700)
}
const watch = new MutationObserver(entries=>{
  illuminate()
  for (const e of entries) if(e.target.matches('button.on')){
    animateIcon(e.target)
    if(!motion.matches && !document.body.classList.contains('still')){
      for(const el of document.querySelectorAll('#title,#details,#hero,#cards')){
        el.animate([{transform:'translateY(7px)',opacity:.45},{transform:'none',opacity:1}],{duration:290,easing:'ease-out'})
      }
    }
  }
})
for(const b of buttons){
  watch.observe(b,{attributes:true,attributeFilter:['class']})
  b.addEventListener('pointerenter',()=>{hover=b;illuminate();animateIcon(b)})
  b.addEventListener('pointerleave',()=>{hover=null;illuminate()})
  b.addEventListener('focus',()=>{if(b.matches(':focus-visible')){focus=b;illuminate();animateIcon(b)}})
  b.addEventListener('blur',()=>{focus=null;illuminate()})
}
watch.observe(document.body,{attributes:true,attributeFilter:['class']})
document.addEventListener('visibilitychange',illuminate)
motion.addEventListener('change',illuminate)
illuminate()


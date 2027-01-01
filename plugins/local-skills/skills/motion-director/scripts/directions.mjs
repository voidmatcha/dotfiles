// Columns are art directions A/B/C. Rows are identical narrative beats.
import {chromium} from 'playwright-core'
import {resolve, join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdtempSync,rmSync,writeFileSync,readFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'

const [out,beats,...films]=process.argv.slice(2)
const times=beats?.split(',').map(Number)
if (!out?.endsWith('.png') || films.length!==3 || times?.length!==3 ||
    !times.every((v,i)=>Number.isFinite(v)&&v>=0&&(!i||times[i-1]<v)))
  throw Error('directions.mjs board.png 1,6,13 A.html B.html C.html')
const dir=mkdtempSync(join(tmpdir(),'motion-'))
const ff=(...args)=>execFileSync('ffmpeg',['-v','error','-nostdin',...args])
let browser,ratio
const signatures=new Set()
try {
  for (const [col,file] of films.entries()){
    let page
    if (/\.html?$/i.test(file)){
      browser??=await chromium.launch({channel:'chrome'})
      page=await browser.newPage({viewport:{width:1920,height:1080}})
      await page.route(/^https?:/,r=>r.abort())
      await page.goto(pathToFileURL(resolve(file)).href+'?render')
      await page.waitForFunction(()=>typeof window.draw==='function'||typeof window.seek==='function')
      await page.evaluate(()=>document.fonts.ready)
    }
    const frames=[]
    for (const [row,t] of times.entries()){
      const dst=join(dir,'input'+(row*3+col)+'.png')
      if (page){
        const data=await page.evaluate(async t=>{
          if(window.VIDEO && t>=window.VIDEO.duration) throw Error('Beat outside film')
          await (window.seek??window.draw)(t)
          try { return document.querySelector('canvas').toDataURL().split(',')[1] } catch (error) {
            if (error.name !== 'SecurityError') throw error
            throw new Error(error.message + ' Embed trusted image assets as data URLs before drawing.')
          }
        },t)
        writeFileSync(dst,Buffer.from(data,'base64'))
      } else ff('-ss',String(t),'-i',resolve(file),'-frames:v','1',dst)
      const bytes=readFileSync(dst)
      const aspect=bytes.readUInt32BE(16)/bytes.readUInt32BE(20)
      ratio??=aspect
      if(Math.abs(aspect-ratio)>.001) throw Error('Match film aspect ratios')
      // Normalize mixed canvas RGBA and video RGB before the tile filter.
      const normalized=join(dir,(row*3+col)+'.png')
      ff('-i',dst,'-vf','scale=600:-1,format=rgb24',normalized)
      frames.push(readFileSync(normalized).toString('base64'))
    }
    await page?.close()
    signatures.add(frames.join('|'))
  }
  if(signatures.size!==3) throw Error('Duplicate directions at selected beats')
  ff('-i',join(dir,'%d.png'),'-vf','tile=3x3:padding=6:color=0x222222','-frames:v','1','-n',resolve(out))
} finally {
  await browser?.close()
  rmSync(dir,{recursive:true,force:true})
}

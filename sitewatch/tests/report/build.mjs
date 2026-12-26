import {build} from 'vite'
import react from '@vitejs/plugin-react'
import {writeFileSync} from 'node:fs'
const result=await build({configFile:false,plugins:[react()],build:{
  write:false,cssCodeSplit:false,rollupOptions:{input:'tests/report/main.tsx',output:{format:'iife',inlineDynamicImports:true}}
}})
const js=result.output.find(f=>f.type==='chunk').code
const css=result.output.find(f=>f.fileName.endsWith('.css')).source
writeFileSync('tests/report/Notes-Preview.html',`<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>SiteWatch · Fictional Notes Example</title><style>${css}</style></head>
<body><main id="root"></main><script>${js.replace(/<\/script/gi,'<\\/script')}</script></body></html>`)

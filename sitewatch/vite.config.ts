import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { resolve } from 'node:path'
import { readFileSync, writeFileSync } from 'node:fs'

export default defineConfig(({mode})=>{
  const accounts=mode==='accounts'
  const env=loadEnv(mode,process.cwd(),'VITE_')
  const origins=[env.VITE_SITEWATCH_API_ORIGIN,env.VITE_SUPABASE_URL]
  if(accounts){
    for(const origin of origins){
      if(origin===origins[0] && origin==='http://127.0.0.1:8011' && origin!==origins[1])continue
      if(!origin?.startsWith('https://') || new URL(origin).origin!==origin)
        throw Error('Set HTTPS origins (local API may use http://127.0.0.1:8011) in .env.accounts.local without paths or trailing slashes.')
    }
    if(!/^sb_publishable_[a-zA-Z0-9_-]+$/.test(env.VITE_SUPABASE_PUBLISHABLE_KEY)||env.VITE_SUPABASE_PUBLISHABLE_KEY.endsWith('REPLACE_ME'))
      throw Error('Set the public Supabase publishable key in .env.accounts.local.')
  }
  return {
  plugins: [react(),accounts&&{
    name:'sitewatch-account-manifest',
    writeBundle(options){
      const file=resolve(options.dir!, 'manifest.json')
      const manifest=JSON.parse(readFileSync(file,'utf8'))
      manifest.name='SiteWatch Accounts'
      manifest.description='Monitor confirmed domains with your SiteWatch account.'
      manifest.host_permissions=origins.map(origin=>new URL(origin).protocol+'//'+new URL(origin).hostname+'/*')
      writeFileSync(file,JSON.stringify(manifest,null,2))
    }
  }],
  base: './',
  build: {
    outDir: mode==='public-demo'?'dist-public-demo':accounts?'dist-accounts':'dist',
    rollupOptions: {
      input: {
        index: resolve(__dirname, 'index.html'),
        popup: resolve(__dirname, 'popup.html'),
        dashboard: resolve(__dirname, 'dashboard.html'),
        onboarding: resolve(__dirname, 'onboarding.html'),
        background: resolve(__dirname, 'src/background.ts'),
      },
      output: { entryFileNames: chunk => chunk.name === 'background' ? 'background.js' : 'assets/[name]-[hash].js' }
    }
  }
}
})

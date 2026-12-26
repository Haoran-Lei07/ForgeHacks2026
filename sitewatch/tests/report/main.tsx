import {createRoot} from 'react-dom/client'
import fixture from './fixture.json'
import {Preview} from './Preview'
import '../../src/styles.css'
import './preview.css'

createRoot(document.getElementById('root')!).render(
  <Preview input={fixture} source="Notes Example incident notice" reader="preview" revision={1}/>
)

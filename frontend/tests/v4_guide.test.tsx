import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {JudgeJourney} from '../src/v4_guide'

afterEach(cleanup)

it('does not attach an unrelated historical run to the latest change',()=>{
 const navigate=vi.fn()
 render(<JudgeJourney changes={[{id:'new-change',title:'New',state:'DRAFT',revision:2}]}
  runs={[{id:'old-run',change_id:'old-change',state:'COMPLETED',decision:'PASS'}]}
  onNavigate={navigate}/>)
 fireEvent.click(screen.getByRole('button',{name:'Open Evidence & Reports'}))
 expect(navigate).toHaveBeenCalledWith('Evidence & Reports',undefined,undefined)
})

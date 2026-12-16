import {describe,it,expect} from 'vitest'
import {toMinor,fromMinor,minorInput} from '../src/money'

describe('exact monetary input',()=>{
 it('round trips minor units without floating point',()=>{
  for(const amount of [1,999999,500001,1000000000000]) expect(toMinor(minorInput(amount))).toBe(amount)
  expect(fromMinor(500001)).toBe('₹5,000.01')
 })
 it('rejects precision loss, invalid and out-of-bound amounts',()=>{
  for(const raw of ['0','-1','1.001','NaN','1e3','10000000000.01']) expect(()=>toMinor(raw)).toThrow()
 })
})

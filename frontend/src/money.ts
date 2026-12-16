/** Exact decimal-string conversion; never uses binary floating point. */
export function toMinor(raw:string):number {
 const value=raw.trim().replace(/,/g,'')
 if(!/^\d+(?:\.\d{1,2})?$/.test(value)) throw new Error('Enter a positive amount with at most two decimal places')
 const [whole,fraction='']=value.split('.')
 const amount=BigInt(whole)*100n+BigInt((fraction+'00').slice(0,2))
 if(amount<=0n||amount>1000000000000n) throw new Error('Amount is outside the supported range')
 return Number(amount)
}
export function fromMinor(amount:number):string {
 if(!Number.isSafeInteger(amount)) return String(amount)
 const abs=BigInt(Math.abs(amount)),units=abs/100n,minor=abs%100n
 return `${amount<0?'-':''}₹${units.toLocaleString('en-IN')}.${String(minor).padStart(2,'0')}`
}
export function minorInput(amount:number):string {
 if(!Number.isSafeInteger(amount)||amount<0) throw new Error('Invalid minor-unit amount')
 const value=BigInt(amount)
 return `${value/100n}.${String(value%100n).padStart(2,'0')}`
}

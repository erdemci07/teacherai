'use client';
import{createContext,useContext,useEffect,useState}from'react';import type{User}from'firebase/auth';import{onAuthStateChanged,signOut}from'firebase/auth';import{getFirebaseAuth,firebaseConfigured}from'../lib/firebase';
type Context={user:User|null;loading:boolean;logout:()=>Promise<void>;token:()=>Promise<string|null>};const AuthContext=createContext<Context|null>(null);
// RELEASE-MATH-V1 §4.2: Playwright derlemesi (NEXT_PUBLIC_E2E_AUTH=fake) sahte bir oturumla açılır. Değer derleme anında
// gömülür; production derlemesinde tanımsızdır ve dağıtım planı bu değişkenle yapılan derlemeyi reddeder.
const E2E_AUTH=process.env.NEXT_PUBLIC_E2E_AUTH==='fake';
const E2E_USER={uid:'e2e-user',email:null,displayName:'E2E',getIdToken:async()=>'e2e-token'} as unknown as User;
export function AuthProvider({children}:{children:React.ReactNode}){const[user,setUser]=useState<User|null>(E2E_AUTH?E2E_USER:null),[loading,setLoading]=useState(firebaseConfigured&&!E2E_AUTH);useEffect(()=>firebaseConfigured&&!E2E_AUTH?onAuthStateChanged(getFirebaseAuth(),value=>{setUser(value);setLoading(false)}):()=>undefined,[]);return <AuthContext.Provider value={{user,loading,logout:()=>E2E_AUTH?Promise.resolve():signOut(getFirebaseAuth()),token:()=>user?user.getIdToken():Promise.resolve(null)}}>{children}</AuthContext.Provider>}
export function useAuth(){const value=useContext(AuthContext);if(!value)throw new Error('AuthProvider gerekli');return value}
export async function currentToken(){if(!firebaseConfigured)return null;return getFirebaseAuth().currentUser?.getIdToken()??null}

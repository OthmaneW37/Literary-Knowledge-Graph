import { useCallback, useEffect, useState } from 'react'
import { api, type Account } from '../api'

/** Accounts of the publishing house, managed by an administrator. */
export function UsersPage({me}:{me:string}) {
  const [users,setUsers]=useState<Account[]>([])
  const [username,setUsername]=useState('')
  const [password,setPassword]=useState('')
  const [role,setRole]=useState<Account['role']>('user')
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [busy,setBusy]=useState(false)

  const load=useCallback(async()=>{setUsers((await api.users()).users)},[])
  useEffect(()=>{load().catch(e=>setError((e as Error).message))},[load])

  const act=async(work:()=>Promise<unknown>,done:string)=>{
    setBusy(true);setError('');setNotice('')
    try{await work();await load();setNotice(done)}catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  const create=()=>act(async()=>{await api.createUser({username,password,role});setUsername('');setPassword('');setRole('user')},`Compte « ${username.trim().toLowerCase()} » créé.`)
  const resetPassword=(user:Account)=>{
    const value=window.prompt(`Nouveau mot de passe pour ${user.username} (12 caractères minimum) :`)
    if(value)act(()=>api.updateUser(user.username,{password:value}),`Mot de passe de ${user.username} remplacé.`)
  }

  return <section className="users-page">
    <div className="page-title"><div><div className="page-kicker">ADMINISTRATION · ÉQUIPE &amp; ACCÈS</div><h1>Équipe de la librairie</h1><p>Les comptes des libraires et lecteurs. Un administrateur crée les accès, attribue les rôles et désactive un compte sans effacer ses fiches ni ses cartons.</p></div></div>
    {error&&<div className="notice notice--error" role="alert"><p>{error}</p></div>}
    {notice&&<div className="notice" role="status"><p>{notice}</p></div>}
    <form className="user-form" onSubmit={e=>{e.preventDefault();create()}}>
      <h2>Nouveau compte</h2>
      <label className="field-label" htmlFor="new-user">Nom d’utilisateur</label>
      <input id="new-user" autoComplete="off" value={username} onChange={e=>setUsername(e.target.value)} placeholder="prenom-nom"/>
      <label className="field-label" htmlFor="new-password">Mot de passe initial</label>
      <input id="new-password" type="password" autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="12 caractères minimum"/>
      <label className="field-label" htmlFor="new-role">Rôle</label>
      <select id="new-role" value={role} onChange={e=>setRole(e.target.value as Account['role'])}><option value="user">Lecteur</option><option value="admin">Administrateur</option></select>
      <button className="primary-button" type="submit" disabled={busy||username.trim().length<3||password.length<12}>Créer le compte</button>
    </form>
    <table className="users-table">
      <thead><tr><th>Compte</th><th>Rôle</th><th>État</th><th>Actions</th></tr></thead>
      <tbody>{users.map(user=><tr key={user.username} className={user.disabled?'user-disabled':''}>
        <td>{user.username}{user.username===me&&<small> (vous)</small>}</td>
        <td><select aria-label={`Rôle de ${user.username}`} value={user.role} disabled={busy} onChange={e=>act(()=>api.updateUser(user.username,{role:e.target.value as Account['role']}),`Rôle de ${user.username} mis à jour.`)}><option value="user">Lecteur</option><option value="admin">Administrateur</option></select></td>
        <td>{user.disabled?'Désactivé':'Actif'}</td>
        <td className="button-row">
          <button className="text-button" disabled={busy} onClick={()=>resetPassword(user)}>Nouveau mot de passe</button>
          {user.username!==me&&<button className={user.disabled?'text-button':'text-button text-danger'} disabled={busy} onClick={()=>act(()=>api.updateUser(user.username,{disabled:!user.disabled}),user.disabled?`${user.username} réactivé.`:`${user.username} désactivé : ses sessions sont fermées.`)}>{user.disabled?'Réactiver':'Désactiver'}</button>}
        </td>
      </tr>)}</tbody>
    </table>
  </section>
}

#Requires -PSEdition Desktop
# What sending your key means (the same text as KEY_NOTE in remote.py)
$KeyNote = @'
Sending your key: advanced, use with care

It adds this computer's key to the account you log into on a server, so no password is needed any more. It is meant for a NAS, a Linux
server or a handheld. For a computer that hosts with these tools, use Pair instead: a paired client only ever reaches the games.

Nobody is asked on the server: the account's password is the approval, and the key works right away. (With Pair, you approve or deny it
on the host.)

What the tools do for you:
- The key is limited to file transfer: no command line, no programs, no tunnels to other computers.
- It is pull only unless you choose otherwise: the server then refuses every change made with it.
- If the server can't limit a key this way, the key is taken out again.

What that can't do:
- The key can read every file that account can read, not only your games.
- With pull and push it can also change or delete those files, even the one that holds its limits. Somebody with a copy of the key
  could lift them.
- The key has no passphrase: whoever copies the file romtools_ed25519 from this computer can use it.

To be safe:
- Use an account on the server that is only for this and only reaches the games folder; never an administrator.
- Choose pull only when you don't push to that server.
- A server you can reach from the internet should turn down passwords and take only keys. Send my key can't get in there then: send it
  from your home network if passwords still work there, or add the key by hand (Key help shows how).
- Changing the account's password does not stop a key. After a leaked password, also delete the keys you don't know from
  .ssh/authorized_keys there.
- Lost or sold this computer? On the server, delete its line from .ssh/authorized_keys. It ends with "romtools:", the remote's name and
  this computer's name.
- A key sent with version 1.22.0 or older has no limits. Send it again to replace it with a limited one.
'@

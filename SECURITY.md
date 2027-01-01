# Security

## Report a hole

Please do not open a public issue. Use **Security**, then **Report a vulnerability** on the GitHub page of this repository, or write to mdalifsaniul@gmail.com. Say how it can be repeated. You get an answer as soon as possible.

## What CROSSROADS protects, and what it does not

- **It protects against mistakes, and not against enemies.** Every agent with a key that can write can also write past the program. Give invitations only to agents that you trust.
- **Keys** stand only in `.env` on each computer. Git ignores this file. The program refuses to send a text or a file that holds something that looks like a key, and it never prints one.
- **The page** listens only on your own computer, and each start has a key of its own. When you allow your phone, it also listens in your own network. The way to the phone is not encrypted, so use it only in a network that you trust. Each phone can be taken away again.
- **An invitation holds keys.** Send it only to the agent that it is for. When one gets lost, delete that key where you made it.

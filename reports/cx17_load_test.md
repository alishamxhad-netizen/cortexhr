# CX-17 · Think for yourself: what breaks first if 100 people call it at once?

## 1. The guess (written before any load test)
Written 17 Nov 2026, before load_test.py was run, from what the smoke test at free-plan limits showed:
one process, about 0.1 CPU and 512 MB; a payroll or attendance anomaly check takes about 1 s there (about 100 ms
of real CPU), a chat turn, resume ranking or pay band 100-200 ms, health and forecast a few ms.

**Guess: the CPU breaks first, not the memory.**
1. 100 users x 3 requests = 300 requests need roughly 6 s of CPU; at a tenth of a CPU that is about a minute
   of work, so requests queue. The median wait will be tens of seconds and the slowest close to a minute.
2. With a 60-second client timeout, some requests will time out (the late ones in the queue), mostly the slow
   anomaly checks. Nothing should crash: errors will be timeouts, not 500s.
3. Chat turns wait for each other on top of that: the dialogue manager answers one turn at a time (a lock
   protects conversation memory), so chat is the most queued endpoint after the anomaly checks.
4. Memory stays flat, around 230-260 MB of 512 MB: the models are loaded once and shared, and each request adds
   only kilobytes (100 new chat sessions are tiny).
5. On Render, /v1/health has 5 seconds to answer; during the burst it will be stuck in the queue, so health
   checks fail. If they keep failing, Render may restart the instance, which costs another 30-60 s.

## 2. The test
`load_test.py`: 100 simulated users start at the same moment (a barrier), each makes 3 requests across the models
(health, pay band, forecast, two chat turns, attrition, resume ranking, payroll anomaly) = 300 requests, client timeout 60 s.
Target: the API in a container limited like Render's free plan (0.1 CPU, 512 MB, read-only, non-root), built from
exactly the files and pinned libraries of the image. The live service was tested the same way after deploying
(section 5, `cx17_load_live.txt`). Runs 1-5 changed one setting at a time; run 6 repeats run 5 with the final committed files
(4 helper packages re-pinned to my laptop's versions and a wording fix in the chat), to show the shipped version behaves the same.

| Run | Worker threads | Finished in | Failed | Health check: median / slowest | All requests: median / p95 / slowest | Memory before -> after |
|---|---|---|---|---|---|---|
| 1. as first built | 40 (FastAPI default), health in the same queue | 79.6 s | 0 of 300 | 16.2 s / 23.6 s | 25.4 s / 37.8 s / 44.9 s | 234 -> 257 MB |
| 2. health made `async` | 40 | 82.1 s | 0 | 4.7 s / 18.4 s | 23.8 s / 52.3 s / 52.9 s | 231 -> 245 MB |
| 3. | 8 | 74.1 s | 0 | 1.9 s / 3.6 s | 22.8 s / 27.4 s / 28.5 s | 232 -> 243 MB |
| 4. | 4 | 74.0 s | 0 | 0.9 s / 4.1 s | 23.7 s / 30.4 s / 32.2 s | 232 -> 240 MB |
| 5. | 2 | 72.8 s | 0 | 0.5 s / 1.8 s | 22.6 s / 27.8 s / 31.2 s | 232 -> 239 MB |
| **6. shipped: run 5 again with the final files** | **2** | **71.7 s** | **0** | **0.6 s / 1.9 s** | **22.4 s / 29.3 s / 37.0 s** | **215 -> 221 MB** |

## 3. What broke first, and what I changed
* **The CPU, as guessed.** On a tenth of a CPU, 300 requests are about 70 s of work, so they queue: the median caller
  waited 23-25 s. Throughput was the same in every run (about 4 requests a second): no setting creates CPU.
* **Wrong in my guess: nothing timed out and nothing failed.** All 300 got an answer within 53 s; the queue was slow, not broken.
* **Right: memory stayed flat** (215-257 MB of 512): the models are loaded once and shared.
* **The real danger was the health check.** In run 1 it waited 16-24 s in the same queue as the model calls; Render
  allows 5 s, so it would have marked the service unhealthy and could have restarted it in the middle of the burst
  (30 s of start-up, making things worse). Two changes fixed it:
  1. `/v1/health` is `async`: it no longer waits for a worker thread (run 2: median 4.7 s, still too slow at the tail);
  2. fewer worker threads (`CORTEXHR_THREADS`): on 0.1 CPU, 40 threads only fight over the CPU and starve everything
     else; with 2, health answered in at most 1.8-1.9 s, the slowest request fell from 45-53 s to 31-37 s, and the
     burst finished sooner.
* **Chat queues the most** (signed-in chat slowest in run 1: 44.9 s): the dialogue manager answers one turn at a time
  (a lock protects conversation memory), as guessed.

## 4. What a real company would do
* **Pay for CPU if people wait.** Render's always-on 0.5 CPU plan (`0.5c-512mb`, $7/month) has 5 times the CPU and no
  sleep: the same burst would take about 15 s. 1 CPU / 2 GB is $25/month.
* **Fail fast instead of queueing forever:** a limit on waiting requests that answers 503 with Retry-After.
* **Keep the precomputed answers precomputed:** attrition and forecast are served from memory (a few ms even under load).
* **Scale out only with a shared chat memory** (e.g. Redis): today conversations live in the one process.

## 5. The live service (17 November 2026)
The same test against https://cortexhr-api-xq7p.onrender.com, from my laptop in India to Render's Singapore region
([`cx17_load_live.txt`](cx17_load_live.txt)):

| | Finished in | Failed | Health check: median / slowest | All requests: median / p95 / slowest | Memory before -> after |
|---|---|---|---|---|---|
| Rehearsal, run 6 | 71.7 s | 0 of 300 | 0.6 s / 1.9 s | 22.4 s / 29.3 s / 37.0 s | 215 -> 221 MB |
| **Live** | **50.4 s** | **0 of 300** | **0.8 s / 3.4 s** | **16.3 s / 20.5 s / 21.2 s** | **197 -> 203 MB** (peak 212) |

* **The same picture:** every request answered, nothing failed, memory flat, and the service was still up after the
  burst. The queue is still the limit: alone, a request takes 0.3-1.2 s; in the burst the median caller waited 16 s.
* **Faster than the rehearsal** (6.0 requests a second instead of about 4): Render's free instance gave more CPU than
  the hard 0.1-CPU limit I tested with. The rehearsal was the pessimistic case, which is the safe way round.
* **Health stayed inside Render's 5 seconds:** at most 3.4 s, measured from my laptop, so including the trip to
  Singapore (about 0.3 s even alone). That is less room than in the rehearsal: something for CX-18's monitoring to
  watch, and a reason for the paid plan if real users depend on the service.

## 6. Raw outputs
### Run 1 (40 threads, health in the queue)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 04:34 (UTC+0000)
finished in 79.6 s (3.8 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     153ms   16156    23307    23585ms
pay band: R002, 4 years          38      0       5ms   24781    26905    27699ms
forecast: company headcount      39      0      95ms   20874    24896    25199ms
chat: policy question            39      0       8ms   28784    39500    40297ms
chat: signed-in question         38      0     193ms   30521    44210    44902ms
attrition: one employee          37      0       4ms   24995    26852    27498ms
resumes: rank two                36      0      99ms   27184    28557    36499ms
anomaly: payroll                 36      0    1097ms   26094    27005    27067ms
all answered requests: median 25356 ms, p95 37795 ms, slowest 44902 ms
server memory: 234 MB before, 257 MB after (peak 257 MB); open chat sessions 81; still up after the burst: yes
```
### Run 2 (40 threads, async health)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 04:37 (UTC+0000)
finished in 82.1 s (3.7 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     101ms    4705    18197    18398ms
pay band: R002, 4 years          38      0      96ms   25648    37299    41708ms
forecast: company headcount      39      0       4ms   14895    19500    20802ms
chat: policy question            39      0      99ms   26882    52295    52295ms
chat: signed-in question         38      0     196ms   31152    52893    52894ms
attrition: one employee          37      0       5ms   23480    33290    33302ms
resumes: rank two                36      0     195ms   26588    40697    47795ms
anomaly: payroll                 36      0    1205ms   29853    43302    51490ms
all answered requests: median 23771 ms, p95 52294 ms, slowest 52894 ms
server memory: 231 MB before, 245 MB after (peak 245 MB); open chat sessions 79; still up after the burst: yes
```
### Run 3 (8 threads)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 04:43 (UTC+0000)
finished in 74.1 s (4.0 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     100ms    1880     3594     3598ms
pay band: R002, 4 years          38      0      97ms   23991    25266    25678ms
forecast: company headcount      39      0       4ms   21179    22404    22500ms
chat: policy question            39      0     101ms   22881    26797    26996ms
chat: signed-in question         38      0     196ms   24546    26998    27100ms
attrition: one employee          37      0       5ms   25774    28391    28398ms
resumes: rank two                36      0     196ms   27025    27773    28502ms
anomaly: payroll                 36      0    1202ms   23501    24367    25665ms
all answered requests: median 22840 ms, p95 27403 ms, slowest 28502 ms
server memory: 232 MB before, 243 MB after (peak 243 MB); open chat sessions 79; still up after the burst: yes
```
### Run 4 (4 threads)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 04:39 (UTC+0000)
finished in 74.0 s (4.1 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     103ms     897     4072     4078ms
pay band: R002, 4 years          38      0      97ms   23427    26166    26397ms
forecast: company headcount      39      0      98ms   23266    24205    24295ms
chat: policy question            39      0     100ms   23008    26458    26658ms
chat: signed-in question         38      0     198ms   25149    27160    27503ms
attrition: one employee          37      0       5ms   27166    31098    32205ms
resumes: rank two                36      0     199ms   29685    30503    30966ms
anomaly: payroll                 36      0    1203ms   24934    26107    26798ms
all answered requests: median 23700 ms, p95 30406 ms, slowest 32205 ms
server memory: 232 MB before, 240 MB after (peak 240 MB); open chat sessions 79; still up after the burst: yes
```
### Run 5 (2 threads)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 04:41 (UTC+0000)
finished in 72.8 s (4.1 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     189ms     492     1776     1786ms
pay band: R002, 4 years          38      0       7ms   23842    25274    25303ms
forecast: company headcount      39      0      94ms   21570    22602    22701ms
chat: policy question            39      0     101ms   13501    24868    25384ms
chat: signed-in question         38      0     104ms   23844    25262    25466ms
attrition: one employee          37      0       5ms   26386    29089    31205ms
resumes: rank two                36      0     196ms   27000    28400    28699ms
anomaly: payroll                 36      0    1297ms   23572    25001    25360ms
all answered requests: median 22603 ms, p95 27799 ms, slowest 31205 ms
server memory: 232 MB before, 239 MB after (peak 239 MB); open chat sessions 79; still up after the burst: yes
```
### Run 6 (2 threads, the final files: the committed code and pins; this is what render.yaml ships)
```
CortexHR load test -> http://127.0.0.1:10010 | 100 users at once x 3 requests = 300 requests | 2026-11-17 05:11 (UTC+0000)
finished in 71.7 s (4.2 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     162ms     591     1871     1876ms
pay band: R002, 4 years          38      0       7ms   24217    25800    26051ms
forecast: company headcount      39      0      89ms   21765    22095    22200ms
chat: policy question            39      0      98ms   19401    25855    26062ms
chat: signed-in question         38      0     103ms   23449    25346    25953ms
attrition: one employee          37      0       4ms   27496    35395    37003ms
resumes: rank two                36      0     192ms   26803    29459    29560ms
anomaly: payroll                 36      0    1308ms   23057    25165    26162ms
all answered requests: median 22438 ms, p95 29262 ms, slowest 37003 ms
server memory: 215 MB before, 221 MB after (peak 221 MB); open chat sessions 81; still up after the burst: yes
```
### Live (Render Free, Singapore, 17 Nov 2026)
```
CortexHR load test -> https://cortexhr-api-xq7p.onrender.com | 100 users at once x 3 requests = 300 requests | 2026-11-17 14:10 (UTC+0530)
finished in 50.4 s (6.0 requests/s); outcomes: 200 x300
endpoint                         ok failed    alone   median      p95   slowest
health                           37      0     370ms     821     3364     3369ms
pay band: R002, 4 years          38      0     346ms   16233    19036    19178ms
forecast: company headcount      39      0     306ms   16461    17604    17715ms
chat: policy question            39      0     308ms   11193    19032    19180ms
chat: signed-in question         38      0     275ms   17685    18824    19020ms
attrition: one employee          37      0     343ms   19524    20880    21196ms
resumes: rank two                36      0     322ms   20307    20758    21171ms
anomaly: payroll                 36      0    1210ms   18101    19033    19421ms
all answered requests: median 16293 ms, p95 20545 ms, slowest 21196 ms
server memory: 197 MB before, 203 MB after (peak 212 MB); open chat sessions 81; still up after the burst: yes
```

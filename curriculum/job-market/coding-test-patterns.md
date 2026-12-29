# 장비 SW 코딩테스트 패턴 문제집 (C#)

문제 문장의 신호를 보고 도구를 먼저 고르면 절반은 풀린 것입니다. 하루 두 문제씩, AI 없이 15분 풀고 풀이를 엽니다.

- **장비 회사 시험 순서:** A(장비) → R(코드 읽기) → W(WPF) → V(비전) → 1~27번
- **답안 확인:** 예시와 정답은 [`coding-test/mobot-answers`](coding-test/mobot-answers/Program.cs)가 자동으로 검사합니다. W5~W9, W11, R6, R7, SQL은 이 검사에 없습니다.

## 유형 고르는 법

| 문제에 이런 말이 있으면 | 유형 | 도구 |
| --- | --- | --- |
| 몇 번, 종류별 개수 | 1. 세기 | `Dictionary` |
| 이미 나온, 중복 | 2. 중복 제거 | `HashSet` |
| 쉼표나 공백으로 된 기록 | 3. 문자열 나누기 | `Split`, `TryParse` |
| 먼저 A순, 같으면 B순 | 4. 정렬 | `OrderBy`, `ThenBy` |
| 짝이 맞는지, 가장 최근 것 | 5. 짝 맞추기 | `Stack` |
| 들어온 순서, 최근 N개만 | 6. 버퍼 | `Queue` |
| N번 연속 | 7. 연속 구간 | 연속 횟수 변수 |
| 이웃한 K개의 합이나 최대 | 8. 슬라이딩 윈도우 | 더하고 빼기 |
| 양 끝에서 좁히기 | 9. 투 포인터 | 왼쪽, 오른쪽 변수 |
| 구간 합을 여러 번 | 10. 누적 합 | 합 배열 |
| 정렬된 자료, 이상인 첫 위치 | 11. 이분 탐색 | `lo`, `hi`, `mid` |
| 최소 몇 칸 이동 | 12. BFS | `Queue` + 거리 배열 |
| 붙어 있는 덩어리 | 13. 라벨링 | `Queue` + 방문 배열 |
| 상태가 바뀜, 명령 처리 | 14. 상태 기계 | `if` 규칙표 |
| 겹치지 않게 최대 몇 개 | 15. 그리디 | 정렬 후 하나씩 선택 |
| 제한 안에서 최대 이익 | 16. DP | 이전 결과 배열 |
| 모든 조합 | 17. 완전 탐색 | 재귀 |
| 길마다 시간이 다름 | 18. 다익스트라 | 최단 시간 배열 |
| 주변 9칸 | 19. 영상 필터 | 이중 반복문 |
| 표 두 개를 이어 조회 | 20. SQL | `JOIN`, `GROUP BY` |
| 앞으로 가고 회전하는 명령 | 21. 시뮬레이션 | 방향 배열 |
| k칸 밀기 | 22. 배열 회전 | 나머지 `%` |
| 같은 묶음인지 | 25. Union-Find | 부모 배열 |
| 급한 것 먼저 | 26. 힙 | `PriorityQueue` |
| 시작과 끝 표시, 반토막 난 수신 | A1, A2. 패킷 | 남은 데이터 보관 |
| N회 연속일 때만 알람 | A9. 디바운싱 | 연속 횟수 변수 |
| 상태 코드의 비트 | A11, A18. 비트 | `&`, `<<` |
| 이 코드의 결과나 버그는 | R1~R7. 코드 읽기 | 정수 나눗셈, 람다, 공유 변수 |

**푸는 순서:** 예시를 손으로 풀기 → 유형 고르기 → 순서를 주석으로 쓰기 → 코드 → 빈 입력과 끝값 확인

**답안 맨 위에 항상 쓰는 세 줄**

```csharp
using System;
using System.Linq;
using System.Collections.Generic;
```

## 장비 유형 A1~A20 (가장 먼저)

깨진 데이터, 중복, 노이즈가 들어와도 멈추지 않고 정상값만 거르는지를 봅니다. **A1, A6, A7, A9, A11** 다섯 개부터 푸세요.

### A1. 태그 사이 글자 꺼내기

`<start>abc<end>`에서 내용만 꺼냅니다. 데이터가 반으로 잘리거나 붙어서 올 수 있습니다. 시작 태그가 겹치면 마지막 것부터 씁니다.

- 1번째 수신: `<start>ab` → 없음
- 2번째 수신: `c<end>x<start><start>de<end><en` → `abc`, `de`
- 3번째 수신: `d><start>f<end>` → `f`

<details><summary>풀이 보기</summary>

끝 태그를 먼저 찾고, 그 앞에서 가장 가까운 시작 태그를 찾습니다. 남은 글자는 버리지 않고 `buf`에 둡니다.

```csharp
const string S = "<start>", E = "<end>";
string buf = "";

public List<string> Feed(string chunk)
{
    var result = new List<string>();
    buf += chunk;
    while (true)
    {
        int e = buf.IndexOf(E, StringComparison.Ordinal);
        if (e < 0) break;                       // 아직 덜 옴
        string head = buf.Substring(0, e);
        int s = head.LastIndexOf(S, StringComparison.Ordinal);
        if (s >= 0) result.Add(head.Substring(s + S.Length));
        buf = buf.Substring(e + E.Length);      // 나머지는 보관
    }
    return result;
}
```

</details>

### A2. 길이가 앞에 붙은 패킷

첫 바이트가 데이터 길이입니다. 덜 왔으면 다음 수신까지 기다립니다.

- 1번째: `3, 10, 20` → 없음
- 2번째: `30, 1, 7` → `[10,20,30]`, `[7]`

<details><summary>풀이 보기</summary>

TCP는 메시지 경계를 지켜 주지 않으므로 이 방식이 필요합니다.

```csharp
readonly List<byte> buf = new List<byte>();

public List<byte[]> Feed(byte[] chunk)
{
    var result = new List<byte[]>();
    buf.AddRange(chunk);
    while (buf.Count >= 1 && buf.Count >= 1 + buf[0])
    {
        int len = buf[0];
        result.Add(buf.GetRange(1, len).ToArray());
        buf.RemoveRange(0, 1 + len);
    }
    return result;
}
```

</details>

### A3. XOR 체크섬 검사

마지막 바이트가 앞 바이트 전부의 XOR이면 정상입니다.

- `0A 1B 11` → `true`, `0A 1B 12` → `false`, `0A ZZ 11` → `false`

<details><summary>풀이 보기</summary>

```csharp
byte[] b;
try { b = hex.Split(' ').Select(x => Convert.ToByte(x, 16)).ToArray(); }
catch (Exception ex) when (ex is FormatException || ex is OverflowException || ex is ArgumentException) { return false; }
if (b.Length < 2) return false;
byte x2 = 0;
for (int i = 0; i < b.Length - 1; i++) x2 ^= b[i];
return x2 == b[b.Length - 1];
```

</details>

### A4. 이름=값에서 값 찾기

`TEMP=25.4;PRESS=;ERR`에서 원하는 값을 찾습니다. 비었거나 깨졌으면 `null`입니다.

- `TEMP` → `25.4`, `PRESS` → `null`

<details><summary>풀이 보기</summary>

```csharp
foreach (var part in msg.Split(';'))
{
    int i = part.IndexOf('=');
    if (i <= 0) continue;
    if (part.Substring(0, i).Trim() != key) continue;
    if (double.TryParse(part.Substring(i + 1), NumberStyles.Float,
        CultureInfo.InvariantCulture, out var v)) return v;
}
return null;   // using System.Globalization 필요
```

</details>

### A5. 두 바이트를 숫자로 (엔디안)

`01 2C`를 정수로 바꾸세요.

- 빅 엔디안 → `300`, 리틀 엔디안 → `11265`

<details><summary>풀이 보기</summary>

```csharp
int big    = (b[0] << 8) | b[1];   // 앞이 큰 자리
int little = b[0] | (b[1] << 8);   // 뒤가 큰 자리
```

</details>

### A6. 같은 장비는 최신값만

`"장비,시각,값"`에서 장비마다 가장 늦은 시각의 값을 남깁니다. 공백과 대소문자는 무시합니다.

- 입력: `M1,10,5` / `  m1,20,7 ` / `M2,15,3` / `M1,12,9` / `bad`
- 정답: `M1=7`, `M2=3`

<details><summary>풀이 보기</summary>

처음 값 유지인지 최신값 유지인지 문제에서 먼저 확인합니다. 처음 값이면 `if (!last.ContainsKey(id))`로 바꿉니다.

```csharp
var last = new Dictionary<string, (int time, int value)>(StringComparer.OrdinalIgnoreCase);
foreach (var r in rows)
{
    var p = r.Split(',');
    if (p.Length != 3) continue;
    string id = p[0].Trim();
    if (id == "" || !int.TryParse(p[1], out var t) || !int.TryParse(p[2], out var v)) continue;
    if (!last.TryGetValue(id, out var old) || t >= old.time) last[id] = (t, v);
}
return last.ToDictionary(k => k.Key, k => k.Value.value);
```

</details>

### A7. 이상한 값을 뺀 평균

`null`, `NaN`, 범위 밖 값을 빼고 평균을 구합니다. 정상값이 없으면 0입니다.

- `[20, null, NaN, -999, 30]`, 범위 0~100 → `25`
- `[null]` → `0`

<details><summary>풀이 보기</summary>

마지막 줄의 0 나누기 방어가 채점 지점입니다.

```csharp
double sum = 0; int n = 0;
foreach (var d in data)          // data는 double?[]
{
    if (d == null || double.IsNaN(d.Value)) continue;
    if (d < min || d > max) continue;
    sum += d.Value; n++;
}
return n == 0 ? 0 : sum / n;
```

</details>

### A8. 최근 N개 이동 평균

- `[10, 20, 30, 40]`, N = 2 → `10, 15, 25, 35`

<details><summary>풀이 보기</summary>

```csharp
var q = new Queue<double>(); double sum = 0; var res = new List<double>();
foreach (var x in a)
{
    q.Enqueue(x); sum += x;
    if (q.Count > n) sum -= q.Dequeue();
    res.Add(sum / q.Count);
}
return res;
```

</details>

### A9. N번 연속일 때만 알람 (디바운싱)

80 이상이 3번 연속인 순간의 위치를 구합니다. 한 번 튄 값은 무시합니다.

- `[90, 70, 90, 91, 92, 93]` → `4`

<details><summary>풀이 보기</summary>

`==`로 비교해야 알람이 한 번만 울립니다. `>=`로 쓰면 5번 위치에서도 울립니다.

```csharp
var alarms = new List<int>(); int run = 0;
for (int i = 0; i < temp.Length; i++)
{
    run = temp[i] >= limit ? run + 1 : 0;
    if (run == need) alarms.Add(i);
}
return alarms;
```

</details>

### A10. 켜는 값과 끄는 값이 다른 알람 (히스테리시스)

80 이상이면 켜고, 75 이하가 되어야 끕니다.

- `[79, 80, 77, 75, 79]` → `꺼짐, 켜짐, 켜짐, 꺼짐, 꺼짐`

<details><summary>풀이 보기</summary>

기준이 하나면 80 근처에서 알람이 계속 깜빡입니다.

```csharp
const int On = 80, Off = 75;
bool alarm = false; var res = new List<bool>();
foreach (var t in temp)
{
    if (!alarm && t >= On) alarm = true;
    else if (alarm && t <= Off) alarm = false;
    res.Add(alarm);
}
return res;
```

</details>

### A11. 숫자 하나에 담긴 알람 (비트)

0번 비트부터 `DOOR, TEMP, MOTOR, AIR`입니다. 켜진 알람을 구하세요.

- `5` (2진수 0101) → `DOOR, MOTOR`

<details><summary>풀이 보기</summary>

`== 1`이 아니라 `!= 0`으로 비교합니다. 2번 비트의 결과는 1이 아니라 4이기 때문입니다.

```csharp
string[] names = { "DOOR", "TEMP", "MOTOR", "AIR" };
var on = new List<string>();
for (int i = 0; i < names.Length; i++)
    if ((code & (1 << i)) != 0) on.Add(names[i]);
return on;

// 켜기: code | (1 << i)    끄기: code & ~(1 << i)    뒤집기: code ^ (1 << i)
```

</details>

### A12. 대표 상태 하나 고르기

우선순위는 `EMERGENCY > ERROR > WARNING > RUN > IDLE`입니다.

- `[RUN, WARNING, IDLE]` → `WARNING`

<details><summary>풀이 보기</summary>

```csharp
string[] order = { "EMERGENCY", "ERROR", "WARNING", "RUN", "IDLE" };
foreach (var o in order)
    if (states.Contains(o)) return o;
return "UNKNOWN";
```

</details>

### A13. 응답이 없으면 다시 보내기

정해진 시간 안에 응답이 없으면 `max`번까지 다시 보내고, 끝내 없으면 `false`입니다.

<details><summary>풀이 보기</summary>

이동 명령처럼 두 번 실행되면 안 되는 명령은 **같은 요청 번호**로 보내야 합니다.

```csharp
for (int i = 0; i < max; i++)
{
    var job = send();
    if (await Task.WhenAny(job, Task.Delay(timeoutMs)) == job && await job) return true;
}
return false;   // 통신 오류
```

</details>

### A14. 링 버퍼 직접 만들기

크기가 고정된 배열로 선입선출을 만듭니다. 가득 차면 가장 오래된 값을 덮어씁니다.

- 크기 3에 `1, 2, 3, 4`를 넣고 두 번 빼면 → `2, 3`

<details><summary>풀이 보기</summary>

`count`를 따로 두면 가득 찬 상태와 빈 상태가 헷갈리지 않습니다.

```csharp
class RingBuffer<T>
{
    readonly T[] a; int head, count;
    public RingBuffer(int size) { a = new T[size]; }

    public void Push(T v)
    {
        a[(head + count) % a.Length] = v;
        if (count == a.Length) head = (head + 1) % a.Length;
        else count++;
    }
    public T Pop()
    {
        if (count == 0) throw new InvalidOperationException("비어 있음");
        T v = a[head];
        head = (head + 1) % a.Length;
        count--;
        return v;
    }
}
```

</details>

### A15. 받는 스레드와 처리 스레드 나누기

1~5를 한쪽에서 넣고 다른 쪽에서 더합니다. 정답은 `15`입니다.

<details><summary>풀이 보기</summary>

`BlockingCollection`은 잠금을 안에서 처리합니다. 크기 100을 정해 메모리가 끝없이 늘지 않게 합니다.

```csharp
var q = new BlockingCollection<int>(100);   // using System.Collections.Concurrent
int sum = 0;
var consumer = Task.Run(() => { foreach (var x in q.GetConsumingEnumerable()) sum += x; });
for (int i = 1; i <= 5; i++) q.Add(i);
q.CompleteAdding();
consumer.Wait();
return sum;
```

**데드락을 물으면:** 두 스레드가 서로가 가진 잠금을 기다리는 상태입니다. 모든 곳에서 잠금 순서를 같게 하면 막을 수 있습니다.

</details>

### A16. 싱글톤과 이벤트

프로그램에 하나만 있는 로거와, 값이 바뀔 때만 알리는 센서를 만드세요.

<details><summary>풀이 보기</summary>

`Lazy`는 여러 스레드가 동시에 불러도 한 번만 만듭니다.

```csharp
sealed class Logger
{
    static readonly Lazy<Logger> one = new Lazy<Logger>(() => new Logger());
    public static Logger Instance => one.Value;
    private Logger() { }
}

class Sensor
{
    public event Action<double> Changed;
    double v;
    public double Value
    {
        get => v;
        set { if (v == value) return; v = value; Changed?.Invoke(v); }
    }
}
```

</details>

### A17. CRC-16 계산 (Modbus)

글자 `123456789`의 CRC-16/Modbus는 `4B37`입니다. 직접 계산하세요.

<details><summary>풀이 보기</summary>

한 바이트를 XOR하고, 8번 오른쪽으로 밀면서 빠진 비트가 1이면 `0xA001`을 XOR합니다. 전송할 때는 아래 바이트를 먼저 보냅니다.

```csharp
static ushort Solve(byte[] data)
{
    ushort crc = 0xFFFF;
    foreach (byte b in data)
    {
        crc ^= b;
        for (int i = 0; i < 8; i++)
            crc = (ushort)((crc & 1) != 0 ? (crc >> 1) ^ 0xA001 : crc >> 1);
    }
    return crc;
}
```

</details>

### A18. 켜진 비트 수와 일부 비트 꺼내기

- `13`(1101)에서 켜진 비트 수 → `3` (홀수라서 패리티 1)
- `0xB6`(10110110)의 2번 비트부터 3개 → `5`

<details><summary>풀이 보기</summary>

`v & (v - 1)`은 가장 아래의 1을 하나 지웁니다.

```csharp
static int Solve(int v) { int n = 0; while (v != 0) { v &= v - 1; n++; } return n; }
```

```csharp
static int Solve(int v, int start, int len) => (v >> start) & ((1 << len) - 1);
```

</details>

### A19. 쉼표와 따옴표가 섞인 CSV

- 입력: `M1,"문, 열림","그는 ""OK""",3`
- 정답: `M1` / `문, 열림` / `그는 "OK"` / `3`

<details><summary>풀이 보기</summary>

`Split(',')`은 따옴표 안의 쉼표까지 나눕니다. 따옴표 안인지 기억하는 변수를 둡니다.

```csharp
static List<string> Solve(string line)
{
    var res = new List<string>(); var sb = new StringBuilder(); bool q = false;
    for (int i = 0; i < line.Length; i++)
    {
        char c = line[i];
        if (c == '"')
        {
            if (q && i + 1 < line.Length && line[i + 1] == '"') { sb.Append('"'); i++; }
            else q = !q;
        }
        else if (c == ',' && !q) { res.Add(sb.ToString()); sb.Clear(); }
        else sb.Append(c);
    }
    res.Add(sb.ToString());
    return res;
}
```

</details>

### A20. 축 이동 시간 (사다리꼴 속도)

거리, 최고 속도, 가속도로 이동 시간을 구하세요. 감속도는 가속도와 같습니다.

- 거리 100, 속도 20, 가속도 10 → `7`초
- 거리 10, 속도 20, 가속도 10 → `2`초

<details><summary>풀이 보기</summary>

거리가 짧으면 최고 속도에 닿기 전에 감속합니다. 이 경우를 빠뜨리는 실수가 많습니다.

```csharp
static double Solve(double dist, double vmax, double acc)
{
    if (dist >= vmax * vmax / acc) return dist / vmax + vmax / acc;   // 최고 속도에 도달
    return 2 * Math.Sqrt(dist / acc);                                 // 도달 전에 감속
}
```

</details>

## 비전 유형 V1~V12

영상은 숫자가 든 2차원 배열입니다. **V1, V3, 13번(라벨링)** 부터 푸세요. 폭 재기는 9번, 노이즈 제거는 19번에 있습니다.

### V1. 카메라 버퍼를 흑백으로

카메라 영상은 `byte[]` 한 줄로 옵니다. 한 픽셀은 B, G, R 3바이트이고, 한 행은 `stride`바이트입니다. 세 값의 평균으로 흑백을 만드세요.

- 2×2 영상, stride 8, 첫 픽셀 `30, 60, 90` → `60`

<details><summary>풀이 보기</summary>

행 끝에 빈 바이트가 있을 수 있어 `w * 3`이 아니라 **`stride`** 를 곱합니다. 가장 자주 틀리는 곳입니다.

```csharp
var gray = new byte[w * h];
for (int y = 0; y < h; y++)
for (int x = 0; x < w; x++)
{
    int i = y * stride + x * 3;
    gray[y * w + x] = (byte)((bgr[i] + bgr[i + 1] + bgr[i + 2]) / 3);
}
return gray;
```

</details>

### V2. 기준값 자동으로 정하기 (Otsu)

밝기를 두 무리로 가장 잘 나누는 기준값을 구하세요. 기준값 이하가 어두운 쪽입니다.

- `[10, 10, 20, 200, 210, 210]` → `20`

<details><summary>풀이 보기</summary>

히스토그램을 만들고, 두 무리의 평균 차이가 가장 큰 곳을 고릅니다. 조명이 바뀌는 환경에서 고정 기준값보다 유리합니다.

```csharp
var hist = new int[256];
foreach (var p in px) hist[p]++;
long total = px.Length, sumAll = 0;
for (int i = 0; i < 256; i++) sumAll += (long)i * hist[i];
long w0 = 0, sum0 = 0; double best = -1; int t = 0;
for (int i = 0; i < 256; i++)
{
    w0 += hist[i]; sum0 += (long)i * hist[i];
    long w1 = total - w0;
    if (w0 == 0) continue;
    if (w1 == 0) break;
    double m0 = (double)sum0 / w0, m1 = (double)(sumAll - sum0) / w1;
    double between = (double)w0 * w1 * (m0 - m1) * (m0 - m1);
    if (between > best) { best = between; t = i; }
}
return t;
```

</details>

### V3. 물체 위치와 중심

밝기 `t` 이상인 픽셀을 감싸는 사각형과 중심을 구하세요.

- 4×4 영상 가운데 2×2가 밝음 → 왼쪽 위 `(1,1)`, 크기 `2x2`, 중심 `(1.5, 1.5)`

<details><summary>풀이 보기</summary>

크기는 `최대 - 최소 + 1`입니다. 물체가 없으면 중심 계산에서 0으로 나누게 되니 먼저 막습니다.

```csharp
int x0 = w, y0 = h, x1 = -1, y1 = -1, n = 0; long sx = 0, sy = 0;
for (int y = 0; y < h; y++)
for (int x = 0; x < w; x++)
{
    if (img[y, x] < t) continue;
    x0 = Math.Min(x0, x); x1 = Math.Max(x1, x);
    y0 = Math.Min(y0, y); y1 = Math.Max(y1, y);
    sx += x; sy += y; n++;
}
if (n == 0) return "없음";
double cx = (double)sx / n, cy = (double)sy / n;
```

</details>

### V4. 침식과 팽창

1픽셀 점은 지우고 3×3 물체는 그대로 남기세요.

- 밝은 칸 10개(점 1 + 물체 9) → 침식 후 1개 → 팽창 후 9개

<details><summary>풀이 보기</summary>

침식은 주변이 **모두** 1일 때, 팽창은 **하나라도** 1일 때 1입니다. 침식 후 팽창을 열림 연산이라고 합니다.

```csharp
bool all = true, any = false;
for (int dy = -1; dy <= 1; dy++)
for (int dx = -1; dx <= 1; dx++)
{
    int ny = y + dy, nx = x + dx;
    bool on = ny >= 0 && ny < h && nx >= 0 && nx < w && a[ny, nx] == 1;
    all &= on; any |= on;
}
r[y, x] = (erode ? all : any) ? 1 : 0;   // 모든 y, x에 반복
```

</details>

### V5. 같은 모양 찾기 (템플릿 매칭)

작은 그림과 차이의 합이 가장 작은 위치를 구하세요.

- 3×3 영상의 오른쪽 아래에 있는 2×2 그림 → `(1, 1)`

<details><summary>풀이 보기</summary>

이미 최솟값을 넘으면 그만 더해 시간을 줄입니다.

```csharp
int best = int.MaxValue; var pos = (y: -1, x: -1);
for (int y = 0; y <= H - h; y++)
for (int x = 0; x <= W - w; x++)
{
    int sad = 0;
    for (int i = 0; i < h && sad < best; i++)
        for (int j = 0; j < w; j++)
            sad += Math.Abs(img[y + i, x + j] - tpl[i, j]);
    if (sad < best) { best = sad; pos = (y, x); }
}
return pos;
```

</details>

### V6. 사각형 안의 밝기 합 (적분 영상)

- `1~9`가 든 3×3에서 오른쪽 아래 2×2의 합 → `28`

<details><summary>풀이 보기</summary>

10번 누적 합의 2차원판입니다. 전체 - 위 - 왼쪽 + 두 번 뺀 곳입니다.

```csharp
var s = new int[h + 1, w + 1];
for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++)
        s[y + 1, x + 1] = img[y, x] + s[y, x + 1] + s[y + 1, x] - s[y, x];
return s[y1 + 1, x1 + 1] - s[y0, x1 + 1] - s[y1 + 1, x0] + s[y0, x0];
```

</details>

### V7. 검출 상자가 겹친 비율 (IoU)

상자는 `[왼쪽, 위, 오른쪽, 아래]`입니다.

- `[0,0,2,2]`와 `[1,1,3,3]` → `0.143` (1/7)

<details><summary>풀이 보기</summary>

안 겹치면 폭이 음수가 되므로 `Math.Max(0, ...)`로 막습니다.

```csharp
int w = Math.Max(0, Math.Min(a[2], b[2]) - Math.Max(a[0], b[0]));
int h = Math.Max(0, Math.Min(a[3], b[3]) - Math.Max(a[1], b[1]));
double inter = w * h;
double union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter;
return union == 0 ? 0 : inter / union;
```

</details>

### V8. 치수 합격 판정

픽셀 수를 mm로 바꿔 기준값 ± 허용 오차 안이면 `OK`입니다.

- 101픽셀, 픽셀당 0.1mm, 기준 10 ± 0.1 → `OK`
- 103픽셀 → `NG`

<details><summary>풀이 보기</summary>

소수 계산은 아주 작은 오차가 생겨 경계에서 틀릴 수 있으므로 `1e-9`를 더합니다.

```csharp
double mm = px * mmPerPx;
return Math.Abs(mm - spec) <= tol + 1e-9 ? "OK" : "NG";
```

</details>

### V9. 합성곱과 에지 (Sobel)

3×3 필터를 영상 위에서 움직이며 곱해 더하세요. 가장자리는 계산하지 않습니다.

- `0 0 9 9` 세 줄에 가로 Sobel 필터 → `36, 36`

<details><summary>풀이 보기</summary>

결과 크기는 `높이 - 필터 + 1`입니다. 필터를 뒤집지 않는 이 계산은 엄밀히는 상관(correlation)이고, OpenCV의 `filter2D`도 같은 방식입니다.

```csharp
static int[,] Solve(int[,] img, int[,] k)
{
    int h = img.GetLength(0), w = img.GetLength(1), n = k.GetLength(0), m = k.GetLength(1);
    var r = new int[h - n + 1, w - m + 1];
    for (int y = 0; y <= h - n; y++)
        for (int x = 0; x <= w - m; x++)
            for (int i = 0; i < n; i++)
                for (int j = 0; j < m; j++)
                    r[y, x] += img[y + i, x + j] * k[i, j];
    return r;
}
```

</details>

### V10. 겹친 검출 상자 지우기 (NMS)

상자는 `[왼쪽, 위, 오른쪽, 아래, 점수]`입니다. IoU가 0.5를 넘게 겹치면 점수가 높은 것만 남기세요.

- 점수 0.9와 0.8은 거의 겹치고 0.7은 떨어져 있음 → `0.9, 0.7`

<details><summary>풀이 보기</summary>

점수순으로 정렬하고, 이미 남긴 상자와 많이 겹치지 않으면 남깁니다. `IoU`는 V7과 같은 계산이고 `double`로 받습니다.

```csharp
static List<double[]> Solve(List<double[]> boxes, double limit)
{
    var keep = new List<double[]>();
    foreach (var b in boxes.OrderByDescending(b => b[4]))
        if (keep.All(k => IoU(k, b) <= limit)) keep.Add(b);
    return keep;
}
```

</details>

### V11. 픽셀 사이 값 구하기 (쌍선형 보간)

- `10 20 / 30 40`의 한가운데 → `25`

<details><summary>풀이 보기</summary>

영상을 키우거나 돌릴 때 씁니다. 위쪽 두 값, 아래쪽 두 값, 그 둘 사이 순서로 섞습니다.

```csharp
static double Solve(double[,] img, double y, double x)
{
    int h = img.GetLength(0), w = img.GetLength(1);
    int y0 = (int)y, x0 = (int)x;
    int y1 = Math.Min(y0 + 1, h - 1), x1 = Math.Min(x0 + 1, w - 1);
    double dy = y - y0, dx = x - x0;
    double top = img[y0, x0] * (1 - dx) + img[y0, x1] * dx;
    double bottom = img[y1, x0] * (1 - dx) + img[y1, x1] * dx;
    return top * (1 - dy) + bottom * dy;
}
```

</details>

### V12. 점들에 맞는 직선 (최소제곱)

- 점 `(0,1) (1,3) (2,5)` → 기울기 `2`, 절편 `1`

<details><summary>풀이 보기</summary>

에지 점 여러 개로 부품의 한 변을 구할 때 씁니다. 세로 직선은 기울기가 없으므로 따로 막습니다.

```csharp
static (double a, double b) Solve(double[] x, double[] y)
{
    double mx = x.Average(), my = y.Average(), sxy = 0, sxx = 0;
    for (int i = 0; i < x.Length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) * (x[i] - mx); }
    if (sxx == 0) throw new ArgumentException("세로 직선");
    double a = sxy / sxx;
    return (a, my - a * mx);
}
```

</details>

## WPF 유형 W1~W11

장비 값이 바뀔 때 화면이 멈추지 않고 따라오는지를 봅니다. **W1, W2, W4**부터 푸세요. W1~W4와 W10의 C# 코드는 실행해 확인했고, 나머지는 Windows 화면이나 DLL이 필요해 실행하지 못했습니다.

### W1. 값이 바뀌면 화면도 바뀌게

온도가 바뀌면 화면에 알리고, 80 이상이면 상태가 `ERROR`가 되게 하세요. 같은 값이면 알리지 않습니다.

<details><summary>풀이 보기</summary>

`State`는 `Temp`로 계산되는 값이라 따로 알려야 합니다. 자주 빠뜨리는 줄입니다.

```csharp
class ViewModelBase : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler PropertyChanged;
    protected void Raise([CallerMemberName] string name = null)
        => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
}

class MotorViewModel : ViewModelBase
{
    double temp;
    public double Temp
    {
        get => temp;
        set
        {
            if (temp == value) return;
            temp = value;
            Raise();
            Raise(nameof(State));
        }
    }
    public string State => Temp >= 80 ? "ERROR" : "OK";
}
// using System.ComponentModel; using System.Runtime.CompilerServices;
```

</details>

### W2. 버튼 명령 만들기 (ICommand)

운전 중에는 시작 버튼이 눌리지 않게 하세요.

<details><summary>풀이 보기</summary>

`CanExecute`가 `false`면 버튼이 저절로 꺼집니다. 상태가 바뀔 때 `Refresh`를 불러야 화면이 다시 확인합니다.

```csharp
class RelayCommand : ICommand
{
    readonly Action run; readonly Func<bool> can;
    public RelayCommand(Action run, Func<bool> can = null) { this.run = run; this.can = can; }
    public event EventHandler CanExecuteChanged;
    public bool CanExecute(object p) => can == null || can();
    public void Execute(object p) => run();
    public void Refresh() => CanExecuteChanged?.Invoke(this, EventArgs.Empty);
}

// 사용
Start = new RelayCommand(() => Running = true, () => !Running);
```

</details>

### W3. 알람 목록을 최근 N개만

새 알람을 맨 위에 넣고 `max`개를 넘으면 오래된 것을 지우세요.

- `a, b, c, d`, max = 3 → `d, c, b`

<details><summary>풀이 보기</summary>

`List`는 바뀌어도 화면이 모릅니다. `ObservableCollection`은 추가와 삭제를 알려 줍니다.

```csharp
logs.Insert(0, s);
while (logs.Count > max) logs.RemoveAt(logs.Count - 1);
```

</details>

### W4. 장비 값을 계속 읽기 (폴링)

1초마다 읽고, 한 번 실패해도 계속하며, 창을 닫으면 멈추게 하세요.

<details><summary>풀이 보기</summary>

앞 요청이 끝난 뒤 다음 요청을 보내므로 겹치지 않습니다. `Thread.Sleep`을 쓰면 화면이 멈춥니다.

```csharp
public async Task PollAsync(CancellationToken token)
{
    try
    {
        while (true)
        {
            try { Temp = await ReadAsync(token); }
            catch (Exception ex) when (!(ex is OperationCanceledException)) { Status = "연결 오류"; }
            await Task.Delay(1000, token);
        }
    }
    catch (OperationCanceledException) { }   // 정상 종료
}
```

</details>

### W5. 화면에 연결하기 (XAML)

온도, 상태, 시작 버튼, 알람 목록을 바인딩하세요. 상태가 `ERROR`면 빨간색입니다.

<details><summary>풀이 보기</summary>

```xml
<StackPanel>
  <TextBlock Text="{Binding Temp, StringFormat=F1}"/>
  <TextBlock Text="{Binding State}">
    <TextBlock.Style>
      <Style TargetType="TextBlock">
        <Style.Triggers>
          <DataTrigger Binding="{Binding State}" Value="ERROR">
            <Setter Property="Foreground" Value="Red"/>
          </DataTrigger>
        </Style.Triggers>
      </Style>
    </TextBlock.Style>
  </TextBlock>
  <Button Content="시작" Command="{Binding Start}"/>
  <ListBox ItemsSource="{Binding Logs}"/>
</StackPanel>
```

창에서는 `DataContext = new MotorViewModel();`로 연결합니다.

</details>

### W6. 다른 스레드에서 화면 바꾸기

수신 스레드에서 목록에 추가하면 오류가 납니다. 고치세요.

<details><summary>풀이 보기</summary>

화면은 화면을 만든 스레드에서만 바꿀 수 있습니다. `Invoke`는 끝날 때까지 기다리고 `BeginInvoke`는 맡기고 돌아옵니다.

```csharp
Application.Current.Dispatcher.BeginInvoke(new Action(() => Logs.Insert(0, msg)));
```

</details>

### W7. 카메라 영상을 화면에

받은 JPEG을 백그라운드에서 풀어 화면에 띄우세요.

<details><summary>풀이 보기</summary>

`OnLoad`는 스트림을 닫아도 영상이 남게 하고, `Freeze`는 다른 스레드에서 쓸 수 있게 합니다.

```csharp
static ImageSource Decode(byte[] bytes)
{
    using (var ms = new MemoryStream(bytes))
    {
        var bmp = new BitmapImage();
        bmp.BeginInit();
        bmp.CacheOption = BitmapCacheOption.OnLoad;
        bmp.StreamSource = ms;
        bmp.EndInit();
        bmp.Freeze();
        return bmp;
    }
}

// 사용
Frame = await Task.Run(() => Decode(bytes));
```

</details>

### W8. 상태를 색으로 바꾸기 (IValueConverter)

`true`면 빨강, `false`면 초록을 돌려주는 변환기를 만드세요.

<details><summary>풀이 보기</summary>

```csharp
public class AlarmToBrush : IValueConverter
{
    public object Convert(object value, Type t, object p, CultureInfo c)
        => value is true ? Brushes.Red : Brushes.Green;
    public object ConvertBack(object value, Type t, object p, CultureInfo c)
        => Binding.DoNothing;
}
```

```xml
<Window.Resources><local:AlarmToBrush x:Key="AlarmToBrush"/></Window.Resources>
<Ellipse Fill="{Binding IsAlarm, Converter={StaticResource AlarmToBrush}}"/>
```

</details>

### W9. 바인딩되는 속성을 가진 컨트롤 (DependencyProperty)

직접 만든 게이지에 `Value` 속성을 추가해 바인딩되게 하세요.

<details><summary>풀이 보기</summary>

일반 속성은 바인딩의 **대상**이 될 수 없습니다. `set` 안에는 다른 코드를 넣지 않습니다. 바인딩은 `set`을 거치지 않고 값을 바꾸기 때문입니다.

```csharp
public static readonly DependencyProperty ValueProperty =
    DependencyProperty.Register(nameof(Value), typeof(double), typeof(Gauge),
        new FrameworkPropertyMetadata(0.0, FrameworkPropertyMetadataOptions.AffectsRender));

public double Value
{
    get => (double)GetValue(ValueProperty);
    set => SetValue(ValueProperty, value);
}
```

</details>

### W10. 잘못된 입력 알리기 (INotifyDataErrorInfo)

속도는 0~100만 받습니다. 벗어나면 입력칸에 오류를 표시하세요.

- `120` → 오류 있음, `50` → 오류 없음

<details><summary>풀이 보기</summary>

```csharp
class SpeedViewModel : INotifyDataErrorInfo
{
    string error; int speed;
    public event EventHandler<DataErrorsChangedEventArgs> ErrorsChanged;
    public bool HasErrors => error != null;
    public IEnumerable GetErrors(string name) => error == null ? new string[0] : new[] { error };
    public int Speed
    {
        get => speed;
        set
        {
            speed = value;
            error = value < 0 || value > 100 ? "0~100만 입력하세요" : null;
            ErrorsChanged?.Invoke(this, new DataErrorsChangedEventArgs(nameof(Speed)));
        }
    }
}
```

</details>

### W11. C++ DLL 함수 부르기 (P/Invoke)

모션 보드나 카메라 SDK가 C++ DLL일 때 C#에서 부르세요.

<details><summary>풀이 보기</summary>

프로그램과 DLL의 32비트/64비트가 다르면 실행되지 않습니다. 반환된 오류 코드는 꼭 확인합니다. DLL 이름과 함수는 예시입니다.

```csharp
[DllImport("motion.dll", CallingConvention = CallingConvention.Cdecl)]
static extern int MoveAxis(int axis, double position);

int code = MoveAxis(0, 12.5);
if (code != 0) throw new InvalidOperationException($"축 이동 실패: {code}");
```

</details>

**손으로 안 짜고 말로 묻는 것**

- **MVVM:** 화면(View), 화면용 데이터(ViewModel), 실제 데이터(Model)를 나눠 화면 없이도 테스트하기 쉽게 합니다.
- **메모리 누수:** 닫은 창이 이벤트를 구독한 채면 남습니다. 닫을 때 `-=`로 해제하고 타이머를 멈춥니다.

## 코드 읽기 유형 R1~R7

짜는 대신 **"무엇이 나오나요?", "어디가 잘못됐나요?"**를 묻습니다. 먼저 답을 말해 보고 여세요.

### R1. 평균이 이상하다

```csharp
double avg = 7 / 2;   // 얼마일까요?
```

<details><summary>답 보기</summary>

`3`입니다. 정수끼리 나누고 나서 `double`에 넣기 때문입니다. `7 / 2.0`이나 `(double)sum / n`으로 고칩니다.

</details>

### R2. 0, 1, 2가 나와야 하는데

```csharp
var list = new List<Func<int>>();
for (int i = 0; i < 3; i++) list.Add(() => i);
foreach (var f in list) Console.Write(f());
```

<details><summary>답 보기</summary>

`333`입니다. 람다는 값이 아니라 변수 `i`를 기억합니다. 반복문 안에서 `int copy = i;`를 만들어 `copy`를 씁니다.

</details>

### R3. 원본까지 바뀌었다

```csharp
var origin = new List<int> { 1, 2 };
var backup = origin;
origin.Add(3);        // backup.Count는?
```

<details><summary>답 보기</summary>

`3`입니다. 같은 목록을 함께 가리킵니다. `new List<int>(origin)`으로 복사합니다. 목록 안이 클래스 객체라면 객체도 하나씩 새로 만들어야 깊은 복사입니다.

</details>

### R4. 지우다가 멈춘다

```csharp
foreach (var n in nums)
    if (n % 2 == 0) nums.Remove(n);
```

<details><summary>답 보기</summary>

`InvalidOperationException`이 납니다. 도는 중에 목록을 바꿀 수 없습니다. `nums.RemoveAll(n => n % 2 == 0);`으로 고칩니다.

</details>

### R5. 스레드로 세면 숫자가 모자란다

```csharp
Parallel.For(0, 100000, _ => count++);
```

<details><summary>답 보기</summary>

`count++`는 읽기, 더하기, 쓰기 세 단계라 서로 덮어씁니다. `Interlocked.Increment(ref count)`나 `lock`을 씁니다. `lock` 대상은 `this`가 아니라 `private readonly object`로 둡니다.

</details>

### R6. 버튼을 누르면 화면이 멈춘다

```csharp
void Click(object s, RoutedEventArgs e) { Text = LoadAsync().Result; }
```

<details><summary>답 보기</summary>

UI 스레드가 `.Result`에서 기다리고, `LoadAsync`는 끝나려고 UI 스레드를 기다려 서로 멈춥니다. `async void Click`에서 `await LoadAsync()`로 고칩니다. `async void`는 이벤트 처리기에만 쓰고, 안에서 `try/catch`로 오류를 잡습니다.

</details>

### R7. 창을 닫아도 메모리가 줄지 않는다

```csharp
public LogWindow() { Logger.Instance.Added += OnAdded; }
```

<details><summary>답 보기</summary>

프로그램 끝까지 사는 `Logger`가 닫힌 창을 계속 붙잡습니다. 창을 닫을 때 `Logger.Instance.Added -= OnAdded;`로 해제합니다.

</details>

## 기본 유형 1~6

먼저 풀어 보고, 막히면 풀이를 여세요.

### 1. 불량이 잦은 카메라 (세기)

검사 기록 `"카메라 결과"`에서 `NG`가 `n`번 이상인 카메라를 이름순으로 구하세요.

- 입력: `["CAM1 NG", "CAM2 OK", "CAM1 NG", "CAM3 NG"]`, n = 2
- 정답: `CAM1`

<details><summary>풀이 보기</summary>

나누기 → `NG`만 세기 → `n` 이상만 고르기 → 정렬

```csharp
var d = new Dictionary<string, int>();
foreach (var s in logs)
{
    var p = s.Split(' ');
    if (p[1] != "NG") continue;
    d.TryGetValue(p[0], out var c);   // 없으면 c는 0
    d[p[0]] = c + 1;
}
return d.Where(k => k.Value >= n).Select(k => k.Key).OrderBy(k => k).ToList();
```

</details>

### 2. 같은 요청은 한 번만 실행 (중복 제거)

응답이 끊기면 같은 요청 번호가 다시 옵니다. 실제로 실행할 번호만 처음 나온 순서대로 구하세요.

- 입력: `["R1", "R2", "R1", "R3", "R2"]`
- 정답: `R1, R2, R3`

<details><summary>풀이 보기</summary>

`Add`는 이미 있던 값이면 `false`를 돌려줍니다.

```csharp
var seen = new HashSet<string>();
var run = new List<string>();
foreach (var id in ids)
    if (seen.Add(id)) run.Add(id);
return run;
```

</details>

### 3. 시리얼 메시지 검사 (문자열 나누기)

메시지는 `"장치,명령,체크섬"`입니다. 장치 + 명령 = 체크섬인 메시지의 명령만 구하세요. 깨진 메시지는 버립니다.

- 입력: `["3,5,8", "2,7,1", "x,1,1", "4,9,13"]`
- 정답: `5, 9`

<details><summary>풀이 보기</summary>

개수 확인 → 숫자인지 확인 → 체크섬 비교. `int.Parse`는 `x`에서 오류가 나므로 `TryParse`를 씁니다.

```csharp
var ok = new List<int>();
foreach (var m in msgs)
{
    var p = m.Split(',');
    if (p.Length != 3) continue;
    if (!int.TryParse(p[0], out var id)) continue;
    if (!int.TryParse(p[1], out var cmd)) continue;
    if (!int.TryParse(p[2], out var sum)) continue;
    if (id + cmd == sum) ok.Add(cmd);
}
return ok;
```

</details>

### 4. 출고 순서 정하기 (정렬)

주문 `"지역 시각 번호"`를 지역순, 같은 지역이면 시각순으로 정렬해 번호를 구하세요.

- 입력: `["SEOUL 10:30 A3", "BUSAN 11:00 A1", "SEOUL 09:10 A2"]`
- 정답: `A1, A2, A3`

<details><summary>풀이 보기</summary>

두 번째 기준은 `OrderBy`가 아니라 `ThenBy`입니다. 시각이 두 자리로 맞춰져 있어 글자 순서로 비교해도 됩니다.

```csharp
return orders.Select(s => s.Split(' '))
             .OrderBy(p => p[0], StringComparer.Ordinal)
             .ThenBy(p => p[1], StringComparer.Ordinal)
             .Select(p => p[2]).ToList();
```

</details>

### 5. 작업 시작과 끝 짝 맞추기 (스택)

작업은 나중에 시작한 것부터 끝나야 합니다. 기록이 올바른지 판단하세요.

- 입력 1: `["BEGIN A", "BEGIN B", "END B", "END A"]` → `true`
- 입력 2: `["BEGIN A", "BEGIN B", "END A", "END B"]` → `false`

<details><summary>풀이 보기</summary>

괄호 짝 문제와 같습니다. 끝났을 때 스택이 비어 있는지도 확인합니다.

```csharp
var st = new Stack<string>();
foreach (var s in logs)
{
    var p = s.Split(' ');
    if (p[0] == "BEGIN") st.Push(p[1]);
    else if (st.Count == 0 || st.Pop() != p[1]) return false;
}
return st.Count == 0;
```

</details>

### 6. 최신 영상만 남기기 (큐)

버퍼에는 `cap`장만 담깁니다. 가득 차면 가장 오래된 영상을 버립니다. 마지막에 남은 영상을 구하세요.

- 입력: `[1, 2, 3, 4, 5]`, cap = 2
- 정답: `4, 5`

<details><summary>풀이 보기</summary>

넣기 **전에** 가득 찼는지 확인합니다.

```csharp
var q = new Queue<int>();
foreach (var f in frames)
{
    if (q.Count == cap) q.Dequeue();
    q.Enqueue(f);
}
return q.ToList();
```

</details>

## 탐색 유형 7~13

### 7. 같은 색이 연속으로 나오면 판정 (연속 구간)

같은 색이 `need`번 연속 나온 순간의 위치(0부터)를 구하세요. 없으면 -1입니다.

- 입력: `[RED, RED, BLUE, BLUE, BLUE]`, need = 3
- 정답: `4`

<details><summary>풀이 보기</summary>

앞과 같으면 +1, 다르면 1로 되돌립니다. 0이 아니라 1입니다.

```csharp
int run = 0;
for (int i = 0; i < colors.Length; i++)
{
    run = (i > 0 && colors[i] == colors[i - 1]) ? run + 1 : 1;
    if (run == need) return i;
}
return -1;
```

</details>

### 8. 오류가 가장 몰린 시간대 (슬라이딩 윈도우)

분마다 오류 수가 있습니다. 연속 `k`분 동안의 오류 합 중 최댓값을 구하세요.

- 입력: `[1, 0, 3, 2, 0, 1]`, k = 3
- 정답: `5`

<details><summary>풀이 보기</summary>

매번 다시 더하지 않고, 새 값을 더하고 빠진 값을 뺍니다.

```csharp
int sum = 0, best = 0;
for (int i = 0; i < err.Length; i++)
{
    sum += err[i];
    if (i >= k) sum -= err[i - k];
    if (i >= k - 1) best = Math.Max(best, sum);
}
return best;
```

</details>

### 9. 부품 폭 재기 (투 포인터)

한 줄의 밝기에서 `t` 이상인 왼쪽 끝과 오른쪽 끝 사이의 픽셀 수를 구하세요.

- 입력: `[10, 20, 200, 30, 210, 15]`, t = 128
- 정답: `3`

<details><summary>풀이 보기</summary>

양 끝에서 안쪽으로 좁힙니다. 개수는 `r - l + 1`입니다. 실제 길이는 여기에 픽셀당 mm를 곱합니다.

```csharp
int l = 0, r = line.Length - 1;
while (l <= r && line[l] < t) l++;
while (l <= r && line[r] < t) r--;
return r - l + 1;
```

</details>

### 10. 구간 생산량 (누적 합)

시간대별 생산량에서 `[시작, 끝]` 구간의 합을 여러 번 구하세요.

- 입력: `[5, 3, 0, 8, 2]`, 질문 `[0,2] [1,3] [4,4]`
- 정답: `8, 11, 2`

<details><summary>풀이 보기</summary>

합 배열을 한 칸 길게 만들면 0번부터 시작하는 구간도 예외 없이 계산됩니다.

```csharp
var s = new int[made.Length + 1];
for (int i = 0; i < made.Length; i++) s[i + 1] = s[i] + made[i];
return queries.Select(q => s[q[1] + 1] - s[q[0]]).ToArray();
```

</details>

### 11. 이 시각 이후 첫 기록 (이분 탐색)

정렬된 시각에서 `target` 이상인 첫 위치를 구하세요. 없으면 배열 길이입니다.

- 입력: `[100, 120, 120, 150]`
- 정답: target 120 → `1`, target 200 → `4`

<details><summary>풀이 보기</summary>

조건에 맞으면 왼쪽으로, 아니면 오른쪽으로 절반씩 버립니다.

```csharp
int lo = 0, hi = times.Length;
while (lo < hi)
{
    int mid = lo + (hi - lo) / 2;
    if (times[mid] >= target) hi = mid;
    else lo = mid + 1;
}
return lo;
```

</details>

### 12. 장애물을 피하는 로봇 (BFS)

`#`은 장애물입니다. 왼쪽 위에서 오른쪽 아래까지 최소 이동 횟수를 구하세요. 길이 없으면 -1입니다. 출발 칸은 비어 있습니다.

```
..#
.#.
...   → 정답 4
```

<details><summary>풀이 보기</summary>

큐는 가까운 칸부터 꺼내므로 처음 도착한 거리가 최소입니다. 거리를 1부터 시작하면 0을 "안 가 본 칸"으로 쓸 수 있습니다.

```csharp
int h = map.Length, w = map[0].Length;
var dist = new int[h, w];
int[] dy = { -1, 1, 0, 0 }, dx = { 0, 0, -1, 1 };
var q = new Queue<(int y, int x)>();
q.Enqueue((0, 0));
dist[0, 0] = 1;
while (q.Count > 0)
{
    var (y, x) = q.Dequeue();
    if (y == h - 1 && x == w - 1) return dist[y, x] - 1;
    for (int d = 0; d < 4; d++)
    {
        int ny = y + dy[d], nx = x + dx[d];
        if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
        if (map[ny][nx] == '#' || dist[ny, nx] != 0) continue;
        dist[ny, nx] = dist[y, x] + 1;
        q.Enqueue((ny, nx));
    }
}
return -1;
```

</details>

### 13. 불량 덩어리 세기 (라벨링)

밝기 `t` 이상인 칸이 상하좌우로 붙으면 한 덩어리입니다. `minArea`칸 이상인 덩어리 수를 구하세요.

```
200 210  10  10
190  10  10 220
 10  10  10  10
 10 230 240  10   → t = 128, minArea = 2, 정답 2
```

<details><summary>풀이 보기</summary>

12번과 뼈대가 같습니다. 모든 칸을 돌며 아직 안 본 밝은 칸마다 새로 시작하는 점만 다릅니다.

```csharp
int h = img.GetLength(0), w = img.GetLength(1), count = 0;
var seen = new bool[h, w];
int[] dy = { -1, 1, 0, 0 }, dx = { 0, 0, -1, 1 };
for (int y = 0; y < h; y++)
for (int x = 0; x < w; x++)
{
    if (img[y, x] < t || seen[y, x]) continue;
    int area = 0;
    var q = new Queue<(int y, int x)>();
    q.Enqueue((y, x));
    seen[y, x] = true;
    while (q.Count > 0)
    {
        var c = q.Dequeue();
        area++;
        for (int d = 0; d < 4; d++)
        {
            int ny = c.y + dy[d], nx = c.x + dx[d];
            if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
            if (img[ny, nx] < t || seen[ny, nx]) continue;
            seen[ny, nx] = true;   // 넣을 때 표시
            q.Enqueue((ny, nx));
        }
    }
    if (area >= minArea) count++;
}
return count;
```

</details>

## 응용 유형 14~19

### 14. 설비 상태 바꾸기 (상태 기계)

처음은 `IDLE`입니다. 마지막 상태와 무시된 명령 수를 구하세요.

- `IDLE`에서 `START` → `RUN`
- `RUN`에서 `STOP` → `IDLE`
- 어디서든 `ERROR` → `ERROR`
- `ERROR`에서 `RESET` → `IDLE`
- 그 밖의 명령은 무시

입력: `[START, START, ERROR, STOP, RESET, START]`, 정답: `RUN 2`

<details><summary>풀이 보기</summary>

규칙을 한 줄에 하나씩 옮기고, 마지막 `else`에서 무시된 수를 셉니다.

```csharp
string s = "IDLE";
int ignored = 0;
foreach (var e in events)
{
    if (e == "ERROR") s = "ERROR";
    else if (s == "IDLE" && e == "START") s = "RUN";
    else if (s == "RUN" && e == "STOP") s = "IDLE";
    else if (s == "ERROR" && e == "RESET") s = "IDLE";
    else ignored++;
}
return s + " " + ignored;
```

</details>

### 15. AGV 한 대의 최대 작업 수 (그리디)

작업마다 `[시작, 끝]` 시각이 있습니다. 겹치지 않게 최대 몇 개를 할 수 있나요? 끝나는 시각에 바로 다음 작업을 시작할 수 있습니다.

- 입력: `[1,4] [3,5] [4,7] [6,8] [7,9]`
- 정답: `3`

<details><summary>풀이 보기</summary>

**빨리 끝나는** 작업부터 고릅니다. 시작 시각순으로 고르면 틀릴 수 있습니다.

```csharp
int count = 0, end = 0;
foreach (var j in jobs.OrderBy(j => j[1]))
    if (j[0] >= end) { count++; end = j[1]; }
return count;
```

</details>

### 16. 제한 시간 안의 최대 이익 (DP)

작업마다 시간과 이익이 있고 한 번씩만 할 수 있습니다. 시간 `T` 안에서 최대 이익을 구하세요.

- 입력: 시간 `[2, 3, 4]`, 이익 `[30, 50, 60]`, T = 5
- 정답: `80`

<details><summary>풀이 보기</summary>

`dp[t]`는 시간 t까지 얻을 수 있는 최대 이익입니다. 큰 시간부터 거꾸로 돌아야 같은 작업을 두 번 하지 않습니다.

```csharp
var dp = new int[T + 1];
for (int i = 0; i < time.Length; i++)
    for (int t = T; t >= time[i]; t--)
        dp[t] = Math.Max(dp[t], dp[t - time[i]] + value[i]);
return dp[T];
```

</details>

### 17. 무게가 딱 맞는 부품 조합 (완전 탐색)

부품을 골라 무게 합이 `target`이 되는 방법의 수를 구하세요.

- 입력: `[1, 2, 3, 4]`, target = 5
- 정답: `2` (1+4, 2+3)

<details><summary>풀이 보기</summary>

부품마다 "넣는다"와 "안 넣는다" 두 갈래로 나눕니다. 부품이 20개 안팎일 때까지 쓸 만합니다.

```csharp
static int Solve(int[] w, int target, int i = 0, int sum = 0)
{
    if (i == w.Length) return sum == target ? 1 : 0;
    return Solve(w, target, i + 1, sum + w[i])   // 넣는다
         + Solve(w, target, i + 1, sum);         // 안 넣는다
}
```

</details>

### 18. 구역 사이 최단 시간 (다익스트라)

길은 `[구역, 구역, 시간]`이고 양방향입니다. 출발에서 도착까지 최단 시간을 구하세요. 못 가면 -1입니다.

- 입력: 구역 4개, 길 `[0,1,5] [0,2,1] [2,1,2] [1,3,1]`, 0 → 3
- 정답: `4` (0 → 2 → 1 → 3)

<details><summary>풀이 보기</summary>

아직 확정하지 않은 구역 중 가장 가까운 곳을 확정하고, 그 이웃의 시간을 줄입니다. 한 칸의 비용이 모두 같으면 12번 BFS로 충분합니다.

```csharp
const int INF = 1000000000;
var g = new List<(int to, int t)>[n];
for (int i = 0; i < n; i++) g[i] = new List<(int to, int t)>();
foreach (var r in roads) { g[r[0]].Add((r[1], r[2])); g[r[1]].Add((r[0], r[2])); }
var dist = Enumerable.Repeat(INF, n).ToArray();
var done = new bool[n];
dist[start] = 0;
for (int k = 0; k < n; k++)
{
    int u = -1;
    for (int i = 0; i < n; i++)
        if (!done[i] && (u == -1 || dist[i] < dist[u])) u = i;
    if (dist[u] == INF) break;
    done[u] = true;
    foreach (var e in g[u])
        dist[e.to] = Math.Min(dist[e.to], dist[u] + e.t);
}
return dist[goal] == INF ? -1 : dist[goal];
```

</details>

### 19. 점 노이즈 지우기 (영상 필터)

가장자리를 뺀 모든 칸을 주변 3×3의 중앙값으로 바꾸세요.

```
10  10  10
10 255  12
10  11  10   → 가운데 255가 10이 됨
```

<details><summary>풀이 보기</summary>

9개를 정렬한 가운데는 `v[4]`입니다. 원본에 덮어쓰면 다음 칸 계산이 틀어지므로 결과 배열을 따로 둡니다.

```csharp
int h = img.GetLength(0), w = img.GetLength(1);
var res = (int[,])img.Clone();
for (int y = 1; y < h - 1; y++)
for (int x = 1; x < w - 1; x++)
{
    var v = new List<int>();
    for (int dy = -1; dy <= 1; dy++)
        for (int dx = -1; dx <= 1; dx++)
            v.Add(img[y + dy, x + dx]);
    v.Sort();
    res[y, x] = v[4];
}
return res;
```

</details>

## SQL 유형 20

주문 표와 상품 표를 이어 세 가지를 조회합니다.

| orders.id | orders.region |
| --- | --- |
| 1 | SEOUL |
| 2 | SEOUL |
| 3 | BUSAN |

| items.order_id | items.status |
| --- | --- |
| 1 | DONE |
| 1 | WAIT |
| 2 | DONE |

### 20-1. 주문별 상품 수 (상품이 없는 주문은 0)

정답: 1번 2개, 2번 1개, 3번 0개

<details><summary>풀이 보기</summary>

없는 것도 보여야 하면 `LEFT JOIN`입니다. `COUNT(*)`는 3번을 1로 세므로 상품 쪽 열을 셉니다.

```sql
SELECT o.id, COUNT(i.order_id) AS cnt
FROM orders o
LEFT JOIN items i ON i.order_id = o.id
GROUP BY o.id
ORDER BY o.id;
```

</details>

### 20-2. 대기 상품이 1개 이상인 지역

정답: SEOUL 1개

<details><summary>풀이 보기</summary>

`WHERE`는 묶기 전, `HAVING`은 묶은 뒤의 조건입니다.

```sql
SELECT o.region, COUNT(*) AS wait_cnt
FROM orders o
JOIN items i ON i.order_id = o.id
WHERE i.status = 'WAIT'
GROUP BY o.region
HAVING COUNT(*) >= 1;
```

</details>

### 20-3. 상품이 하나도 없는 주문

정답: 3번

<details><summary>풀이 보기</summary>

```sql
SELECT o.id
FROM orders o
LEFT JOIN items i ON i.order_id = o.id
WHERE i.order_id IS NULL;
```

</details>

## 손코딩과 시뮬레이션 21~27

### 21. 명령대로 움직이는 로봇

`G`는 앞으로, `R`과 `L`은 90도 회전입니다. 벽에 막히면 그 명령은 무시합니다. 3×3에서 왼쪽 위, 동쪽을 보고 시작합니다.

- `GGRGGLG` → `(2,2) E`

<details><summary>풀이 보기</summary>

방향을 0~3 숫자로 두면 회전은 더하기와 나머지로 끝납니다. 왼쪽 회전은 `-1` 대신 `+3`을 씁니다.

```csharp
static string Solve(string cmd, int h, int w)
{
    int[] dy = { -1, 0, 1, 0 }, dx = { 0, 1, 0, -1 };
    int y = 0, x = 0, d = 1;
    foreach (char c in cmd)
    {
        if (c == 'R') d = (d + 1) % 4;
        else if (c == 'L') d = (d + 3) % 4;
        else
        {
            int ny = y + dy[d], nx = x + dx[d];
            if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
            y = ny; x = nx;
        }
    }
    return $"({y},{x}) {"NESW"[d]}";
}
```

</details>

### 22. 컨베이어 k칸 밀기 (배열 회전)

- `[1,2,3,4,5]`, 2칸 → `4, 5, 1, 2, 3`
- `[1,2,3]`, -1칸 → `2, 3, 1`

<details><summary>풀이 보기</summary>

```csharp
static int[] Solve(int[] a, int k)
{
    int n = a.Length; if (n == 0) return a;
    k = ((k % n) + n) % n;
    var r = new int[n];
    for (int i = 0; i < n; i++) r[(i + k) % n] = a[i];
    return r;
}
```

</details>

### 23. 연결 리스트 뒤집기

- `1 → 2 → 3`을 `3 → 2 → 1`로

<details><summary>풀이 보기</summary>

다음 칸을 먼저 저장하고 방향을 바꿉니다.

```csharp
static Node Solve(Node head)
{
    Node prev = null;
    while (head != null) { var next = head.Next; head.Next = prev; prev = head; head = next; }
    return prev;
}
```

</details>

### 24. 퀵 정렬 직접 만들기

- `[5, 3, 8, 1, 3]` → `1, 3, 3, 5, 8`

<details><summary>풀이 보기</summary>

가운데 값을 기준으로 작은 것은 왼쪽, 큰 것은 오른쪽으로 보내고 양쪽을 다시 정렬합니다. 평균 `O(n log n)`입니다.

```csharp
static void Solve(int[] a, int lo, int hi)
{
    if (lo >= hi) return;
    int p = a[lo + (hi - lo) / 2], i = lo, j = hi;
    while (i <= j)
    {
        while (a[i] < p) i++;
        while (a[j] > p) j--;
        if (i <= j) { int t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; }
    }
    Solve(a, lo, j);
    Solve(a, i, hi);
}
```

</details>

### 25. 연결된 장비 묶음 수 (Union-Find)

- 장비 5대, 연결 `[0,1] [1,2] [3,4] [0,2]` → `2`묶음

<details><summary>풀이 보기</summary>

```csharp
static int Solve(int n, int[][] links)
{
    var parent = Enumerable.Range(0, n).ToArray();
    int Find(int v) { while (parent[v] != v) v = parent[v] = parent[parent[v]]; return v; }
    int count = n;
    foreach (var e in links)
    {
        int a = Find(e[0]), b = Find(e[1]);
        if (a == b) continue;
        parent[a] = b; count--;
    }
    return count;
}
```

</details>

### 26. 급한 작업 먼저 (힙)

숫자가 작을수록 급합니다. `(3, 일반) (1, 긴급) (2, 보통)`을 넣으면 `긴급, 보통, 일반` 순서로 나와야 합니다.

<details><summary>풀이 보기</summary>

.NET 6부터는 `PriorityQueue<string, int>`가 있습니다. 직접 만들라고 하면 아래처럼 씁니다.

```csharp
class MinHeap
{
    readonly List<(int pri, string job)> a = new List<(int pri, string job)>();
    public int Count => a.Count;
    public void Push(int pri, string job)
    {
        a.Add((pri, job));
        int i = a.Count - 1;
        while (i > 0 && a[(i - 1) / 2].pri > a[i].pri)
        {
            var t = a[i]; a[i] = a[(i - 1) / 2]; a[(i - 1) / 2] = t;
            i = (i - 1) / 2;
        }
    }
    public string Pop()
    {
        string top = a[0].job;
        a[0] = a[a.Count - 1];
        a.RemoveAt(a.Count - 1);
        int i = 0;
        while (true)
        {
            int l = i * 2 + 1, r = l + 1, m = i;
            if (l < a.Count && a[l].pri < a[m].pri) m = l;
            if (r < a.Count && a[r].pri < a[m].pri) m = r;
            if (m == i) break;
            var t = a[i]; a[i] = a[m]; a[m] = t;
            i = m;
        }
        return top;
    }
}
```

</details>

### 27. 합이 가장 큰 연속 구간

- `[-2, 1, -3, 4, -1, 2, 1, -5, 4]` → `6`

<details><summary>풀이 보기</summary>

앞의 합을 이어 갈지, 여기서 새로 시작할지 매번 고릅니다.

```csharp
static int Solve(int[] a)
{
    int cur = a[0], best = a[0];
    for (int i = 1; i < a.Length; i++)
    {
        cur = Math.Max(a[i], cur + a[i]);
        best = Math.Max(best, cur);
    }
    return best;
}
```

</details>

## 변형은 이렇게 나온다

같은 문제가 그대로 나오기보다 **조건 하나가 바뀝니다.** 아래 질문을 먼저 확인하면 대부분 기존 풀이에서 한 줄만 고치면 됩니다.

| 기본 문제 | 자주 바뀌는 조건 | 고칠 곳 |
| --- | --- | --- |
| A1 태그 | 시작 태그가 겹칠 때 처음 것부터 | `LastIndexOf` → `IndexOf` |
| A6 중복 | 최신값이 아니라 처음 값 유지 | `ContainsKey`일 때 건너뛰기 |
| A7 평균 | 최댓값과 최솟값도 하나씩 제외 | 합에서 빼고 개수를 2 줄이기 |
| A9 알람 | 정상이 M번 이어져야 해제 | 정상 횟수 변수 추가 |
| 12 최단 거리 | 대각선 이동 가능 | 방향 배열을 8개로 |
| 13 덩어리 | 개수 대신 가장 큰 넓이 | `count++` → `Math.Max` |
| V5 매칭 | 밝기가 전체적으로 달라짐 | 평균을 뺀 뒤 비교 |
| 두 유형 합치기 | 로그 파싱 → 중복 제거 → 평균 | A4 + A6 + A7을 순서대로 |

## 유형을 고른 근거와 한계

- 장비: 링 버퍼, 상태 기계, 디바운스, UART 프레임, 비트 연산이 임베디드 코딩 면접에 반복해서 나옵니다. ([Nerdy Electronics](https://nerdyelectronics.com/embedded-systems-interview-preparation/), [Embedded Interview Lab](https://embeddedinterviewlab.com/interview/coding/essentials/), [Embedded Shiksha](https://www.embeddedshiksha.com/blog/c-coding-questions-for-embedded-engineers))
- 비전: IoU, NMS, 합성곱, 크기 조절이 코드로 자주 나옵니다. ([TensorTonic](https://www.tensortonic.com/guides/computer-vision-interview-questions)) 머신비전 실무 범위는 이진화, 블롭, 캘리퍼, 직선 맞추기, 패턴 매칭입니다. ([studyMachineVision](https://github.com/samcho93/studyMachineVision))
- WPF: 변경 알림, `ICommand`, 의존 속성, Dispatcher를 직접 써 보게 합니다. ([Natively](https://heynatively.com/interview-questions/wpf))
- 코드 읽기: 클로저, 구조체, `async void`, 잠금 버그 찾기입니다. ([DataInterview](https://www.datainterview.com/courses/csharp/debug-the-code))
- 큰 장비 회사: 세메스는 삼성 SW 시험과 비슷하다는 현직자 답변이 있고, 삼성은 시뮬레이션, BFS, DP, 구현이 중심입니다. ([코멘토](https://comento.kr/job-questions/%EC%84%B8%EB%A9%94%EC%8A%A4/sw%EC%86%8C%ED%94%84%ED%8A%B8%EC%9B%A8%EC%96%B4/%EC%84%B8%EB%A9%94%EC%8A%A4_sw_%EC%A7%81%EB%AC%B4_%EC%BD%94%ED%85%8C_%EC%9C%A0%ED%98%95_%EB%B0%8F_%EB%82%9C%EC%9D%B4%EB%8F%84_%EC%A7%88%EB%AC%B8-494989), [코드트리](https://www.codetree.ai/blog/ko/2025-%EC%82%BC%EC%84%B1-sw-%EC%97%AD%EB%9F%89%ED%85%8C%EC%8A%A4%ED%8A%B8-%EA%B8%B0%EC%B6%9C-%EC%98%88%EC%83%81-%EB%AC%B8%EC%A0%9C-%EB%B0%8F-%EB%8B%A8%EA%B8%B0-%EC%A4%80%EB%B9%84-%ED%8C%81))

**한계:** 국내 중소 장비·비전 회사의 실제 기출 후기는 공개된 것을 거의 찾지 못했습니다. 그래서 위 자료와 채용공고로 유형을 골랐고, 모든 문제를 담았다고 보장하지 않습니다. 새 문제를 만나면 아래 기록표에 추가합니다.

## 연습 순서와 기록

막힌 문제는 이틀 뒤 빈 화면에서 다시 풉니다.

- [ ] 1주 차: A1, A6, A7, A9, A11, R1~R4, 1, 2번
- [ ] 2주 차: A2, A3, A4, A8, A10, A12, R5~R7, W1, W2, W4
- [ ] 3주 차: A14, A17, V1, V3, V8, V10, 12, 13, 14, 19, 20, 21번
- [ ] 4주 차: 나머지와 틀린 문제 전부

| 날짜 | 문제 | 막힌 줄 | 다시 풀 날 |
| --- | --- | --- | --- |
| | | | |
| | | | |

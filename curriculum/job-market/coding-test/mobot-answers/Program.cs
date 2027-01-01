// coding-test-patterns.md의 예시 입력과 정답을 전부 확인한다. 하나라도 다르면 실패로 끝난다.
using System.Collections.ObjectModel;
using System.Globalization;
using System.Text;

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
int failed = 0, total = 0;

void Check(string id, object actual, object expected)
{
    total++;
    if (Equals(actual?.ToString(), expected?.ToString())) return;
    failed++;
    Console.WriteLine($"{id} 실패: 나온 값 {actual}, 정답 {expected}");
}
string J<T>(IEnumerable<T> a) => string.Join(",", a);

// 1~19 기본
Check("1", J(Basic.N1(new[] { "CAM1 NG", "CAM2 OK", "CAM1 NG", "CAM3 NG" }, 2)), "CAM1");
Check("2", J(Basic.N2(new[] { "R1", "R2", "R1", "R3", "R2" })), "R1,R2,R3");
Check("3", J(Basic.N3(new[] { "3,5,8", "2,7,1", "x,1,1", "4,9,13" })), "5,9");
Check("4", J(Basic.N4(new[] { "SEOUL 10:30 A3", "BUSAN 11:00 A1", "SEOUL 09:10 A2" })), "A1,A2,A3");
Check("5", Basic.N5(new[] { "BEGIN A", "BEGIN B", "END B", "END A" }), true);
Check("5", Basic.N5(new[] { "BEGIN A", "BEGIN B", "END A", "END B" }), false);
Check("6", J(Basic.N6(new[] { 1, 2, 3, 4, 5 }, 2)), "4,5");
Check("7", Basic.N7(new[] { "RED", "RED", "BLUE", "BLUE", "BLUE" }, 3), 4);
Check("8", Basic.N8(new[] { 1, 0, 3, 2, 0, 1 }, 3), 5);
Check("9", Basic.N9(new[] { 10, 20, 200, 30, 210, 15 }, 128), 3);
Check("10", J(Basic.N10(new[] { 5, 3, 0, 8, 2 }, new[] { new[] { 0, 2 }, new[] { 1, 3 }, new[] { 4, 4 } })), "8,11,2");
Check("11", Basic.N11(new[] { 100, 120, 120, 150 }, 120), 1);
Check("11", Basic.N11(new[] { 100, 120, 120, 150 }, 200), 4);
Check("12", Basic.N12(new[] { "..#", ".#.", "..." }), 4);
Check("12", Basic.N12(new[] { ".#", "#." }), -1);
var defects = new int[,] { { 200, 210, 10, 10 }, { 190, 10, 10, 220 }, { 10, 10, 10, 10 }, { 10, 230, 240, 10 } };
Check("13", Basic.N13(defects, 128, 2), 2);
Check("14", Basic.N14(new[] { "START", "START", "ERROR", "STOP", "RESET", "START" }), "RUN 2");
Check("15", Basic.N15(new[] { new[] { 1, 4 }, new[] { 3, 5 }, new[] { 4, 7 }, new[] { 6, 8 }, new[] { 7, 9 } }), 3);
Check("16", Basic.N16(new[] { 2, 3, 4 }, new[] { 30, 50, 60 }, 5), 80);
Check("17", Basic.N17(new[] { 1, 2, 3, 4 }, 5), 2);
Check("18", Basic.N18(4, new[] { new[] { 0, 1, 5 }, new[] { 0, 2, 1 }, new[] { 2, 1, 2 }, new[] { 1, 3, 1 } }, 0, 3), 4);
Check("19", Basic.N19(new int[,] { { 10, 10, 10 }, { 10, 255, 12 }, { 10, 11, 10 } })[1, 1], 10);

// A 장비
var tags = new TagParser();
Check("A1", J(tags.Feed("<start>ab")), "");
Check("A1", J(tags.Feed("c<end>x<start><start>de<end><en")), "abc,de");
Check("A1", J(tags.Feed("d><start>f<end>")), "f");
var packets = new LenParser();
Check("A2", packets.Feed(new byte[] { 3, 10, 20 }).Count, 0);
Check("A2", string.Join("/", packets.Feed(new byte[] { 30, 1, 7 }).Select(J)), "10,20,30/7");
Check("A3", Equipment.A3("0A 1B 11"), true);
Check("A3", Equipment.A3("0A 1B 12"), false);
Check("A3", Equipment.A3("0A ZZ 11"), false);
Check("A4", Equipment.A4("TEMP=25.4;PRESS=;ERR", "TEMP"), 25.4);
Check("A4", Equipment.A4("TEMP=25.4;PRESS=;ERR", "PRESS"), null);
Check("A5", Equipment.Big(new byte[] { 0x01, 0x2C }), 300);
Check("A5", Equipment.Little(new byte[] { 0x01, 0x2C }), 11265);
Check("A6", J(Equipment.A6(new[] { "M1,10,5", " m1,20,7", "M2,15,3", "M1,12,9", "bad" }).Select(k => k.Key + "=" + k.Value)), "M1=7,M2=3");
Check("A7", Equipment.A7(new double?[] { 20, null, double.NaN, -999, 30 }, 0, 100), 25);
Check("A7", Equipment.A7(new double?[] { null }, 0, 100), 0);
Check("A8", J(Equipment.A8(new double[] { 10, 20, 30, 40 }, 2)), "10,15,25,35");
Check("A9", J(Equipment.A9(new[] { 90, 70, 90, 91, 92, 93 }, 80, 3)), "4");
Check("A10", J(Equipment.A10(new[] { 79, 80, 77, 75, 79 })), "False,True,True,False,False");
Check("A11", J(Equipment.A11(5)), "DOOR,MOTOR");
Check("A12", Equipment.A12(new[] { "RUN", "WARNING", "IDLE" }), "WARNING");
int tries = 0;
Check("A13", await Equipment.A13(async () => { tries++; if (tries < 3) await Task.Delay(Timeout.Infinite); return true; }, 3, 50), true);
Check("A13", tries, 3);
Check("A13", await Equipment.A13(async () => { await Task.Delay(Timeout.Infinite); return true; }, 2, 20), false);
var ring = new RingBuffer<int>(3);
foreach (var x in new[] { 1, 2, 3, 4 }) ring.Push(x);
Check("A14", ring.Pop() + "," + ring.Pop() + "," + ring.Count, "2,3,1");
Check("A15", Equipment.A15(), 15);
Check("A16", ReferenceEquals(Logger.Instance, Logger.Instance), true);
var sensor = new Sensor();
int hits = 0;
sensor.Changed += _ => hits++;
sensor.Value = 1; sensor.Value = 1; sensor.Value = 2;
Check("A16", hits, 2);
Check("A17", Extra.A17(Encoding.ASCII.GetBytes("123456789")).ToString("X4"), "4B37");
Check("A18", Extra.A18Ones(13) + "," + Extra.A18Field(0xB6, 2, 3), "3,5");
Check("A19", string.Join("|", Extra.A19("M1,\"문, 열림\",\"그는 \"\"OK\"\"\",3")), "M1|문, 열림|그는 \"OK\"|3");

// V 비전
Check("V1", J(Vision.V1(new byte[] { 30, 60, 90, 0, 0, 0, 9, 9, 90, 90, 90, 3, 3, 3, 9, 9 }, 2, 2, 8)), "60,0,90,3");
Check("V2", Vision.V2(new[] { 10, 10, 20, 200, 210, 210 }), 20);
Check("V3", Vision.V3(new int[,] { { 0, 0, 0, 0 }, { 0, 200, 200, 0 }, { 0, 200, 200, 0 }, { 0, 0, 0, 0 } }, 128), "(1,1) 2x2 중심(1.5,1.5)");
var shape = new int[,] { { 1, 0, 0, 0, 0 }, { 0, 0, 1, 1, 1 }, { 0, 0, 1, 1, 1 }, { 0, 0, 1, 1, 1 }, { 0, 0, 0, 0, 0 } };
var eroded = Vision.V4(shape, true);
Check("V4", Vision.Sum(eroded) + "," + Vision.Sum(Vision.V4(eroded, false)), "1,9");
Check("V5", Vision.V5(new int[,] { { 1, 1, 1 }, { 1, 9, 8 }, { 1, 7, 6 } }, new int[,] { { 9, 8 }, { 7, 6 } }), "(1, 1)");
Check("V6", Vision.V6(new int[,] { { 1, 2, 3 }, { 4, 5, 6 }, { 7, 8, 9 } }, 1, 1, 2, 2), 28);
Check("V7", Vision.V7(new[] { 0, 0, 2, 2 }, new[] { 1, 1, 3, 3 }).ToString("0.000"), "0.143");
Check("V8", Vision.V8(101, 0.1, 10, 0.1) + "," + Vision.V8(103, 0.1, 10, 0.1), "OK,NG");
var edge = Extra.V9(new int[,] { { 0, 0, 9, 9 }, { 0, 0, 9, 9 }, { 0, 0, 9, 9 } }, new int[,] { { -1, 0, 1 }, { -2, 0, 2 }, { -1, 0, 1 } });
Check("V9", edge[0, 0] + "," + edge[0, 1], "36,36");
var boxes = new List<double[]> { new[] { 0, 0, 10, 10, 0.9 }, new[] { 1, 1, 10, 10, 0.8 }, new[] { 20, 20, 30, 30, 0.7 } };
Check("V10", J(Extra.V10(boxes, 0.5).Select(b => b[4])), "0.9,0.7");
Check("V11", Extra.V11(new double[,] { { 10, 20 }, { 30, 40 } }, 0.5, 0.5), 25);
Check("V12", Extra.V12(new double[] { 0, 1, 2 }, new double[] { 1, 3, 5 }), "(2, 1)");

// W WPF (화면이 필요 없는 부분)
var vm = new MotorViewModel();
var events = new List<string>();
vm.PropertyChanged += (_, e) => events.Add(e.PropertyName);
vm.Temp = 85; vm.Temp = 85;
Check("W1", J(events) + " " + vm.State, "Temp,State ERROR");
bool running = false;
var start = new RelayCommand(() => running = true, () => !running);
start.Execute(null);
Check("W2", running + "," + start.CanExecute(null), "True,False");
var logs = new ObservableCollection<string>();
foreach (var s in new[] { "a", "b", "c", "d" }) Wpf.AddLog(logs, s, 3);
Check("W3", J(logs), "d,c,b");
var poller = new Poller();
await poller.PollAsync(new CancellationTokenSource(300).Token);
Check("W4", J(poller.log.Take(3)) + "," + poller.log.Last(), "값 1,오류,값 3,정상 종료");
var speed = new SpeedViewModel { Speed = 120 };
bool wrong = speed.HasErrors;
speed.Speed = 50;
Check("W10", wrong + "," + speed.HasErrors, "True,False");

// 21~26 손코딩과 시뮬레이션
Check("21", Extra.N21("GGRGGLG", 3, 3), "(2,2) E");
Check("22", J(Extra.N22(new[] { 1, 2, 3, 4, 5 }, 2)) + "/" + J(Extra.N22(new[] { 1, 2, 3 }, -1)), "4,5,1,2,3/2,3,1");
Node list = null;
foreach (var v in new[] { 3, 2, 1 }) list = new Node { Val = v, Next = list };
var values = new List<int>();
for (var n = Extra.N23(list); n != null; n = n.Next) values.Add(n.Val);
Check("23", J(values), "3,2,1");
var arr = new[] { 5, 3, 8, 1, 3 };
Extra.N24(arr, 0, arr.Length - 1);
Check("24", J(arr), "1,3,3,5,8");
Check("25", Extra.N25(5, new[] { new[] { 0, 1 }, new[] { 1, 2 }, new[] { 3, 4 }, new[] { 0, 2 } }), 2);
var heap = new MinHeap();
heap.Push(3, "일반"); heap.Push(1, "긴급"); heap.Push(2, "보통");
Check("26", heap.Pop() + "," + heap.Pop() + "," + heap.Pop(), "긴급,보통,일반");
Check("27", Extra.N27(new[] { -2, 1, -3, 4, -1, 2, 1, -5, 4 }), 6);
Check("A20", Extra.A20(100, 20, 10) + "," + Extra.A20(10, 20, 10), "7,2");

// R 코드 읽기
Check("R1", 7 / 2 + "," + 7 / 2.0, "3,3.5");
var before = new List<Func<int>>();
for (int i = 0; i < 3; i++) before.Add(() => i);
var after = new List<Func<int>>();
for (int i = 0; i < 3; i++) { int copy = i; after.Add(() => copy); }
Check("R2", J(before.Select(f => f())) + "/" + J(after.Select(f => f())), "3,3,3/0,1,2");
var origin = new List<int> { 1, 2 };
var same = origin; var real = new List<int>(origin);
same.Add(3);
Check("R3", origin.Count + "," + real.Count, "3,2");
var nums = new List<int> { 1, 2, 3, 4 };
bool threw = false;
try { foreach (var n in nums) if (n % 2 == 0) nums.Remove(n); } catch (InvalidOperationException) { threw = true; }
nums = new List<int> { 1, 2, 3, 4 };
nums.RemoveAll(n => n % 2 == 0);
Check("R4", threw + "," + J(nums), "True,1,3");
int shared = 0;
Parallel.For(0, 100000, _ => Interlocked.Increment(ref shared));
Check("R5", shared, 100000);

Console.WriteLine($"{total}개 확인, {failed}개 실패");
return failed == 0 ? 0 : 1;

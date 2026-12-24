// .net GC 메모리 관리자 
// 메모리 추적법 
using System;
using System.Buffers;
using System.Diagnostics;

/* GC 껍데기 너머 CLR 
1. GC Root 선정 : 
- static 
- cpu 레지스터
- GCHandle

2. Mark : 
- 참조 가능 -> Mark(살아있음 상태) 

3. Sweep  
- !Mark 상태 객체는 가비지 상태로 만들어 메모리 해제

4. Compact
- 한 쪽으로 Mark 객체들 모아서 빈 공간 줄이는데, 이 때 프로그램이 잠깐 멈춤 
- 그런데 큰 객체는 옮기면 복구까지 오래걸리므로, 오래돼거나 큰 객체 별로 Gen 영역을 나눠서, 청소 기간을 정함.

*/

using System;

class Program
{
    static void Main()
    {
        Console.WriteLine("=== 0. 현재 프로그램의 메모리 기준선 ===");
        PrintMemory("시작 직후");

        Console.WriteLine("\n=== 1. [나쁜 예] 매번 100KB 배열을 새로 생성 (LOH / Gen 2 압박) ===");
        int gen2Before = GC.CollectionCount(2);
        for (int i = 0; i < 200; i++)
        {
            byte[] frame = new byte[100_000]; // 85KB 이상 -> 매번 LOH(Gen 2) 할당
            frame[0] = (byte)i;
        }
        int gen2After = GC.CollectionCount(2);
        PrintMemory("200번 new 후");
        Console.WriteLine($"Gen 2 GC 발생 횟수 증가: +{gen2After - gen2Before}회");

        Console.WriteLine("\n=== 2. [실무 해결] ArrayPool<byte>.Shared로 버퍼 재사용 ===");
        int gen0Before = GC.CollectionCount(0);
        gen2Before = GC.CollectionCount(2);

        for (int i = 0; i < 200; i++)
        {
            byte[] frame = ArrayPool<byte>.Shared.Rent(100_000); // 빌려 쓰고
            try
            {
                frame[0] = (byte)i;
            }
            finally
            {
                ArrayPool<byte>.Shared.Return(frame); // 반드시 반납
            }
        }

        PrintMemory("ArrayPool 200번 후");
        Console.WriteLine($"Gen 0 증가: +{GC.CollectionCount(0) - gen0Before}회, Gen 2 증가: +{GC.CollectionCount(2) - gen2Before}회");
    }

    static void PrintMemory(string label)
    {
        long managedHeap = GC.GetTotalMemory(false); // CLR 관리 힙 사용량
        long osWorkingSet = Process.GetCurrentProcess().WorkingSet64; // OS가 프로세스에 할당한 물리 메모리
        Console.WriteLine($"[{label}] 관리 힙: {managedHeap / 1024.0:N1} KB | OS 전체 메모리(WorkingSet): {osWorkingSet / (1024.0 * 1024.0):N1} MB");
    }
}

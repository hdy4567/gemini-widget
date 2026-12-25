# 1단계: SDK 로 빌드한다. 이 단계는 최종 이미지에 남지 않는다
FROM mcr.microsoft.com/dotnet/sdk:11.0 AS build
WORKDIR /src
# 프로젝트 파일만 먼저 복사해 패키지를 받는다. 코드만 바뀌면 이 단계는 캐시를 쓴다
COPY *.csproj .
RUN dotnet restore
COPY . .
RUN dotnet publish -c Release -o /app --no-restore

# 2단계: 실행에 필요한 것만 담는다
FROM mcr.microsoft.com/dotnet/aspnet:11.0
WORKDIR /app
COPY --from=build /app .
# 관리자(root)가 아닌 사용자로 실행한다
USER $APP_UID
ENTRYPOINT ["dotnet", "collector.dll", "api"]

# 1단계: SDK 로 빌드한다. 이 단계는 최종 이미지에 남지 않는다
FROM mcr.microsoft.com/dotnet/sdk:11.0 AS build
WORKDIR /src
# TODO: 프로젝트 파일(*.csproj)만 먼저 복사하고 dotnet restore 를 한다. 전부 한 번에 복사하면 코드 한 줄만 고쳐도 무엇을 다시 하나?
COPY . .
RUN dotnet publish -c Release -o /app

# 2단계: 실행에 필요한 것만 담는다
FROM mcr.microsoft.com/dotnet/aspnet:11.0
WORKDIR /app
COPY --from=build /app .
# TODO: root 가 아닌 사용자로 실행한다  (키워드: USER $APP_UID)
ENTRYPOINT ["dotnet", "collector.dll", "api"]

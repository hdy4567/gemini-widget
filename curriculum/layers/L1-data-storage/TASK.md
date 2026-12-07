# ① 데이터·저장 엔진

> 기반: Ch 1, 4 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
로컬 DB(SQLite), RDBMS(PostgreSQL, MSSQL), 인메모리 캐시(Redis), 시계열·컬럼형 DB(Timescale, ClickHouse), 검색·벡터 DB(Elasticsearch, Qdrant)

## 실습 과제
SQLite(Microsoft.Data.Sqlite)로 주문 기록을 저장하고, 트랜잭션·WAL 모드가 Ch4의 어느 원리를 쓰는지 설명한다.

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- 트랜잭션 중간에 프로그램이 죽으면?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.

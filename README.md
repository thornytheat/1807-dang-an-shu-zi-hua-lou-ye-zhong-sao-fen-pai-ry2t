# 档案数字化漏页重扫分派

重扫清单保留卷号、疑似漏页原因和扫描台占用。原卷未定位则冻结。 工作台面向档案数字化班长，处理卷宗重扫单和分派卷宗重扫。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18206`。按分区筛选，点选记录可展开四项实测、修订链和模型的局部响应。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m scanproof.cli evidence
docker compose exec -T app python -m scanproof.cli compare --capacity 0
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)

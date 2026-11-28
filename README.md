# 水泥发运地磅回皮稽核

回皮稽核先冻结净重结算风险，再按双秤复称能力安排。 工作台面向水泥厂地磅稽核员，处理散装车回皮单和发起双秤复称。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18207`。按分区筛选，点选记录可展开四项实测、修订链和模型的局部响应。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m tareproof.cli evidence
docker compose exec -T app python -m tareproof.cli compare --capacity 0
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)

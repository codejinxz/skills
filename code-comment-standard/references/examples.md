# BEFORE / AFTER 语料库

骨架严格保持 `/** → @param → @return → */`（`*` 顶格、两行标签）；槽内填具体语义。改写只动注释，不动代码。

## 例 1：需求章节号 + 空标签（最典型违规）

```java
// BEFORE
/**
* &3.2章节，需求：连续输错5次锁定账号。评审补充：兼容历史缓存。
* @param 入参
* @return 响应
* @author zhang @date 2026-12-10
*/
public LockResult lockAccount(String username) { ... }
```

```java
// AFTER
/**
* 失败次数达阈值时锁定账号，已锁定则直接返回当前状态。
* @param 待锁定的账号名
* @return 锁定是否生效及剩余锁定时长
*/
public LockResult lockAccount(String username) { ... }
```

**例 1 附：同一函数，启用 doclint / IDE 签名校验时的形态**（形参名逐字对齐签名 `username`，整文件统一切换，不与极简形态混用）：

```java
// AFTER（doclint 开）
/**
* 失败次数达阈值时锁定账号，已锁定则直接返回当前状态。
* @param username 待锁定的账号名
* @return 锁定是否生效及剩余锁定时长
*/
public LockResult lockAccount(String username) { ... }
```

## 例 2：复述方法名与代码

```typescript
// BEFORE
/** 获取用户信息。该方法用于 getUserById 场景。
 * @param id
 * @return 结果
 */
function getUserById(id: string) { ... }
```

```typescript
// AFTER
/**
* @param 用户唯一标识
* @return 脱敏后的用户资料；不存在时返回 null
*/
function getUserById(id: string) { ... }
```

## 例 3：过程旁白 + 需求引用

```java
// BEFORE
/** 先判空再遍历再累加。&5.1 需求：优惠不能为负。
 * @param amount 金额
 * @return 金额
 */
```

```java
// AFTER
/**
* 计算实付金额，优惠额按 0 下限截断以避免负价。
* @param 原始金额（分）
* @return 实付金额（分）
*/
```

## 例 4：变更历史

```python
# BEFORE
# 2026-12-10 张三改为重试3次，之前是5次
def fetch(url): ...
```

```python
# AFTER
def fetch(url):
    """第三方限流，最多重试 3 次以免放大流量。"""
```

## 例 5：逐行复述

```javascript
// BEFORE
i++; // i 加 1
return 0; // 返回成功
```

```javascript
// AFTER
i++;
return 0;
```

## 例 6：无返回值

```java
// BEFORE
/**
* @param id
* @return 无
*/
void invalidate(String id) { ... }
```

```java
// AFTER
/**
* @param 待失效的会话ID
*/
void invalidate(String id) { ... }
```

## 例 7：多参数

```java
// AFTER
/**
* @param 手机号，须为脱敏格式
* @param 是否包含历史订单，默认 false
* @return 用户档案；格式非法时抛 IllegalArgumentException
*/
```

## 例 8：装饰标签堆砌

```java
// BEFORE
/**
* 获取ID。
* @param user 用户
* @return ID
* @example getUserId(user)
* @see User
* @since 1.0
*/
```

```java
// AFTER
/**
* @param 用户实体，不可为空
* @return 用户ID，非 null
*/
```

## 例 9：字段与行内 WHY

```java
// BEFORE
int retryCount; // 重试次数
// 因为雪花算法时钟回拨会重复，所以等待
waitForNextTimestamp();
```

```java
// AFTER
int retryCount; // 最大重试次数，不含首次请求
// 时钟回拨会导致雪花 ID 重复，故等待至 lastTimestamp。
waitForNextTimestamp();
```

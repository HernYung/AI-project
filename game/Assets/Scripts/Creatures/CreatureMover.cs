using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 생물의 발과 날개. 길찾기 없이 땅 높이, 경사, 앞의 장애물, 서로 밀어내기만으로 움직인다. 앞을 보고 나아가며(옆걸음 없음) 막히면 옆으로 돌아간다.
    /// Creature가 프레임마다 Walk, Fly, Fall 가운데 하나를 부른다. 할당하지 않는다.
    /// </summary>
    public sealed class CreatureMover
    {
        private const float Gravity = 20f, StepUp = 0.45f, Drop = 4f;
        internal const float PlayerRadius = 0.35f, PlayerHeight = 1.8f;
        private readonly Transform root;
        private readonly CreatureData d;
        private readonly float slopeTan, slopeCos;
        private float yaw, turnRate, speed, detour, nextSteer, stuck, escapeUntil, floor = float.NegativeInfinity, bank, pitch;
        private int side = 1;
        private Vector3 up = Vector3.up, push, escape, velocity, avoid;
        private float pull = Gravity;

        public CreatureMover(Transform root, CreatureData data)
        {
            this.root = root; d = data; yaw = root.eulerAngles.y; side = Random.value < 0.5f ? 1 : -1;
            slopeTan = Mathf.Tan(d.maxSlope * Mathf.Deg2Rad); slopeCos = Mathf.Cos(d.maxSlope * Mathf.Deg2Rad);
        }

        public Vector3 Heading => Quaternion.Euler(0f, yaw, 0f) * Vector3.forward;
        /// <summary>지금 나아가는 속도(m/s).</summary>
        public float Speed => d.flies ? velocity.magnitude : speed;
        public bool Airborne { get; private set; }
        /// <summary>방금 걸음이 벽이나 낭떠러지에 막혔다.</summary>
        public bool Blocked { get; private set; }
        /// <summary>방금 길을 막은 벽.</summary>
        public Collider Wall { get; private set; }
        /// <summary>깊은 물에 들어가지 않는다.</summary>
        public bool Dry { get; set; }
        /// <summary>다친 다리나 날개 때문에 느려진 비율. 1 = 멀쩡함.</summary>
        public float Pace { get; set; } = 1f;

        // ---------- 땅 ----------
        /// <summary>want(수평 속도)로 걷는다. 멈춰 있으면 face를 본다. straight = 돌진: 장애물을 돌아가지 않는다. guided = 길찾기가 준 자리로 간다: 스스로 비켜 갈 각을 찾지 않는다. cheap = 멀리 있다: 드물게 살핀다.</summary>
        public void Walk(float dt, Vector3 want, Vector3 face, bool cheap, bool straight = false, bool guided = false)
        {
            Wall = null; float wish = want.magnitude * Pace, now = Time.time; bool go = wish > 0.05f; Vector3 dir = go ? want / wish : new Vector3(face.x, 0f, face.z); Blocked = false;
            if (go && !straight)
            {
                if (now < escapeUntil) dir = escape;
                else
                {
                    if (guided) detour = 0f; else if (now >= nextSteer) { nextSteer = now + (cheap ? 0.5f : 0.15f); Steer(dir); }
                    dir = Quaternion.AngleAxis(detour, Vector3.up) * dir;
                }
            }
            Turn(dt, dir); if (go) wish *= Mathf.Clamp01(1.15f - Vector3.Angle(Heading, dir) / 100f);
            speed = Mathf.MoveTowards(speed, wish, d.acceleration * (wish < speed ? 2f : 1f) * dt);

            Vector3 at = root.position, step = (Heading * speed + push) * dt; if (!cheap && step.sqrMagnitude > 1e-8f) step = Slide(at, step);
            Vector3 next = KeepOff(at, at + step, dt), normal = up;
            if (CreatureWorld.Ground(next, Mathf.Max(StepUp + 0.1f, d.height * 0.5f), Drop, out RaycastHit g))
            {
                float rise = g.point.y - at.y; normal = g.normal;
                if (rise > StepUp || rise > 0.02f && normal.y < slopeCos || Dry && CreatureLand.Deep(next) && !CreatureLand.Deep(at)) { Blocked = true; next = at; normal = up; }
                else if (rise < -StepUp * 1.5f) { Airborne = true; velocity = Heading * speed; }
                else next.y = Mathf.MoveTowards(at.y, g.point.y, (3f + speed * 2f) * dt);
            }
            else { Blocked = true; next = at; }

            if (Blocked && go) { speed = Mathf.Min(speed, 0.5f); stuck += dt; } else stuck = Mathf.Max(0f, stuck - dt);
            if (stuck > 0.7f && !straight) { stuck = 0f; side = -side; escape = Quaternion.AngleAxis(side * Random.Range(90f, 170f), Vector3.up) * dir; escapeUntil = now + Random.Range(0.8f, 1.6f); }
            if (!cheap && d.length > 2.5f && !Blocked) normal = LongNormal(next, normal);
            up = Vector3.Slerp(up, Vector3.Slerp(Vector3.up, normal, d.tilt), 1f - Mathf.Exp(-7f * dt)); Pose(next);
        }

        private void Pose(Vector3 at) => root.SetPositionAndRotation(at, Quaternion.LookRotation(Vector3.ProjectOnPlane(Heading, up), up));

        private void Turn(float dt, Vector3 dir)
        {
            if (dir.x * dir.x + dir.z * dir.z < 1e-6f) { turnRate = 0f; return; }
            float want = Mathf.Clamp(Mathf.DeltaAngle(yaw, Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg) * 4f, -d.turnSpeed, d.turnSpeed); turnRate = Mathf.MoveTowards(turnRate, want, d.turnSpeed * 6f * dt); yaw += turnRate * dt;
        }

        /// <summary>긴 몸은 앞발과 뒷발 자리로 기울기를 잰다.</summary>
        private Vector3 LongNormal(Vector3 at, Vector3 normal)
        {
            Vector3 h = Heading; float half = d.length * 0.3f, reach = half * slopeTan + 0.6f;
            if (!CreatureWorld.Ground(at + h * half, reach, reach, out RaycastHit a) || !CreatureWorld.Ground(at - h * half, reach, reach, out RaycastHit b)) return normal;
            return Vector3.Cross(a.point - b.point, Vector3.Cross(Vector3.up, h)).normalized;
        }

        /// <summary>앞이 막혔으면 비켜 갈 각을 찾는다. 돌던 쪽을 먼저 본다.</summary>
        private void Steer(Vector3 dir)
        {
            float look = d.length * 0.5f + 1f + speed * 0.7f; if (Clear(dir, look)) { detour = 0f; return; }
            for (int k = 1; k <= 4; k++)
                for (int s = 0; s < 2; s++)
                {
                    float a = (s == 0 ? side : -side) * k * 32f; if (!Clear(Quaternion.AngleAxis(a, Vector3.up) * dir, look)) continue;
                    detour = a; side = a > 0f ? 1 : -1; return;
                }
            detour = side * 170f;
        }

        private bool Clear(Vector3 dir, float look)
        {
            float r = Mathf.Clamp(d.radius * 0.7f, 0.12f, 1.2f); Vector3 at = root.position, from = at + Vector3.up * (r + Mathf.Max(StepUp * 0.7f, d.height * 0.15f));
            if (Physics.SphereCast(from, r, dir, out RaycastHit hit, look, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) && hit.normal.y < 0.6f && !CreatureWorld.IsPlayer(hit.collider)) return false;
            float ahead = Mathf.Min(look, 2.5f + d.radius), reach = ahead * slopeTan + StepUp; if (Dry && CreatureLand.Deep(at + dir * ahead)) return false; // 앞 땅의 경사와 낭떠러지
            return CreatureWorld.Ground(at + dir * ahead, reach + 0.5f, reach + 0.5f, out RaycastHit g) && Mathf.Abs(g.point.y - at.y) <= reach;
        }

        /// <summary>벽에 닿으면 벽을 따라 미끄러진다.</summary>
        private Vector3 Slide(Vector3 at, Vector3 step)
        {
            float length = step.magnitude, reach = Mathf.Max(d.radius, d.length * 0.45f); Vector3 dir = step / length, from = at + Vector3.up * Mathf.Clamp(d.height * 0.45f, StepUp + 0.1f, 1.1f); // 키 큰 몸도 낮은 벽에 걸린다
            if (!Physics.Raycast(from, dir, out RaycastHit hit, reach + length, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || hit.normal.y > 0.6f || CreatureWorld.IsPlayer(hit.collider)) return step;
            Blocked = Vector3.Dot(dir, hit.normal) < -0.7f; Wall = hit.collider; Vector3 n = hit.normal; n.y = 0f; return Vector3.ProjectOnPlane(step, n.normalized);
        }

        /// <summary>플레이어 몸속으로 들어가지 않는다. 겹쳤으면 천천히 비킨다.</summary>
        private Vector3 KeepOff(Vector3 at, Vector3 next, float dt)
        {
            for (int i = 0; i < PlayerHealth.All.Count; i++) next = KeepOff(PlayerHealth.All[i], at, next, dt); return next;
        }
        private Vector3 KeepOff(PlayerHealth p, Vector3 at, Vector3 next, float dt)
        {
            if (p == null || p.Dead) return next; Vector3 feet = p.transform.position; Vector3 off = Off(next, feet); float need = d.radius + PlayerRadius, m = off.magnitude;
            if (m >= need || feet.y > next.y + d.height || feet.y + PlayerHeight < next.y) return next;
            if (Vector3.Dot(next - at, off) > 0f) { next.x = at.x; next.z = at.z; }
            return m > 1e-3f ? next - off * (Mathf.Min(need - m, 3f * dt / Mathf.Max(0.5f, d.radius)) / m) : next;
        }

        /// <summary>몸(앞뒤로 긴 막대)에서 to까지 수평으로 가장 가까운 벡터.</summary>
        private Vector3 Off(Vector3 from, Vector3 to)
        {
            Vector3 h = Heading, v = to - from; v.y = 0f; float half = Mathf.Max(0f, d.length * 0.5f - d.radius); return v - h * Mathf.Clamp(Vector3.Dot(v, h), -half, half);
        }

        /// <summary>몸 겉에서 플레이어 몸 겉까지의 거리.</summary>
        public float Gap(Vector3 feet)
        {
            float flat = Mathf.Max(0f, Off(root.position, feet).magnitude - d.radius - PlayerRadius), low = root.position.y - (d.centered ? d.height * 0.5f : 0f), high = low + d.height;
            float dy = feet.y > high ? feet.y - high : feet.y + PlayerHeight < low ? low - feet.y - PlayerHeight : 0f; return Mathf.Sqrt(flat * flat + dy * dy);
        }

        /// <summary>몸 겉에서 다른 대상의 몸 겉까지의 거리.</summary>
        public float Gap(ICreatureTarget t)
        {
            Vector3 feet = t.Feet; float flat = Mathf.Max(0f, Off(root.position, feet).magnitude - d.radius - t.BodyRadius), low = root.position.y - (d.centered ? d.height * 0.5f : 0f), high = low + d.height;
            float dy = feet.y > high ? feet.y - high : feet.y + t.BodyHeight < low ? low - feet.y - t.BodyHeight : 0f; return Mathf.Sqrt(flat * flat + dy * dy);
        }

        /// <summary>겹친 이웃을 밀어낸다. 큰 쪽이 덜 밀린다. 생각할 때마다 한 번 부른다.</summary>
        public void Separate(Creature self)
        {
            push = Vector3.zero; Vector3 at = root.position; var all = CreatureWorld.All;
            for (int i = 0; i < all.Count; i++)
            {
                Creature o = all[i]; if (o == self || o.Buried || o.data.flies != d.flies) continue;
                Vector3 v = at - o.transform.position; if (!d.flies) v.y = 0f; float need = d.radius + o.data.radius + 0.3f, m = v.magnitude; if (m >= need) continue;
                if (m < 0.01f) { v = Quaternion.Euler(0f, self.GetInstanceID() * 37 % 360, 0f) * Vector3.forward; m = 1f; }
                push += v / m * ((1f - m / need) * 5f * (o.data.Rooted ? 1f : o.data.radius / (o.data.radius + d.radius)));
            }
            push = Vector3.ClampMagnitude(push, 3f);
        }

        // ---------- 공중 ----------
        /// <summary>to를 향해 뛰어오른다.</summary>
        public void Leap(Vector3 to, float leapSpeed)
        {
            Vector3 v = to - root.position; float dy = v.y; v.y = 0f; float t = Mathf.Clamp(v.magnitude / Mathf.Max(1f, leapSpeed), 0.35f, 1.1f);
            velocity = v / t + Vector3.up * (dy / t + 0.5f * Gravity * t); Airborne = true; if (v.sqrMagnitude > 0.01f) yaw = Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg;
        }

        /// <summary>날던 것이 죽어 떨어진다.</summary>
        /// <summary>날던 것이 떨어지기 시작한다. seconds가 있으면 그때 땅 위 lie에 닿게 떨어지는 세기를 맞춘다. 아주 높으면 늦게 닿는다.</summary>
        public void Plummet(float lie, float seconds)
        {
            Airborne = true; if (seconds <= 0f || !CreatureWorld.Ground(root.position, 0.5f, 80f, out RaycastHit g)) return;
            velocity.y = 0f; pull = Mathf.Clamp(2f * (root.position.y - g.point.y - lie) / (seconds * seconds), 0.5f, Gravity * 1.5f);
        }

        /// <summary>뛰어오른 동안과 떨어지는 동안. lie = 닿은 뒤 원점이 땅에서 뜨는 높이.</summary>
        public void Fall(float dt, float lie = 0f)
        {
            velocity.y -= pull * dt; Vector3 at = root.position, flat = new Vector3(velocity.x, 0f, velocity.z) * dt; float len = flat.magnitude;
            if (len > 1e-4f && Physics.Raycast(at + Vector3.up * (d.height * (d.centered ? 0f : 0.5f)), flat, out RaycastHit wall, len + d.radius, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { velocity.x = velocity.z = 0f; flat = Vector3.zero; if (!CreatureWorld.IsPlayer(wall.collider)) Blocked = true; }
            Vector3 next = at + flat + Vector3.up * (velocity.y * dt);
            if (velocity.y <= 0f && CreatureWorld.Ground(next, 0.6f - velocity.y * dt, lie + 0.05f, out RaycastHit g)) { next.y = g.point.y + lie; Airborne = false; pull = Gravity; speed = Mathf.Min(speed, d.runSpeed); velocity = Vector3.zero; }
            up = Vector3.Slerp(up, Vector3.up, 1f - Mathf.Exp(-4f * dt)); Pose(next);
        }

        /// <summary>goal로 날아간다. 땅에서 clear만큼은 떨어지고, 앞이 막히면 위로 넘는다.</summary>
        public void Fly(float dt, Vector3 goal, float wish, Vector3 face, float clear, bool cheap)
        {
            wish *= Pace; Vector3 at = root.position, to = goal - at; float dist = to.magnitude, now = Time.time; Vector3 want = dist > 0.05f ? to / dist * Mathf.Min(wish, dist * 1.6f) : Vector3.zero;
            if (now >= nextSteer)
            {
                nextSteer = now + (cheap ? 0.5f : 0.15f); floor = CreatureWorld.Ground(at, 1f, 300f, out RaycastHit g) ? g.point.y : float.NegativeInfinity; avoid = Vector3.zero; float v = velocity.magnitude;
                if (v > 0.5f && Physics.SphereCast(at, Mathf.Clamp(d.radius * 0.6f, 0.1f, 1.5f), velocity / v, out RaycastHit hit, d.radius + v, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) && !CreatureWorld.IsPlayer(hit.collider) && hit.normal.y < 0.7f) avoid = (hit.normal + Vector3.up) * Mathf.Max(wish, 2f);
            }
            want += avoid + push; if (at.y < floor + clear) want.y = Mathf.Max(want.y, (floor + clear - at.y) * 3f);
            velocity = Vector3.MoveTowards(velocity, want, d.acceleration * dt); Vector3 next = at + velocity * dt; next.y = Mathf.Max(next.y, Mathf.MoveTowards(at.y, floor + d.height * 0.3f, 8f * dt));
            float along = new Vector2(velocity.x, velocity.z).magnitude; Turn(dt, along > 0.8f ? velocity : face); float k = 1f - Mathf.Exp(-4f * dt);
            pitch = Mathf.Lerp(pitch, Mathf.Clamp(Mathf.Atan2(velocity.y, along + 0.5f) * Mathf.Rad2Deg, -60f, 45f) * d.tilt, k); bank = Mathf.Lerp(bank, Mathf.Clamp(turnRate * 0.45f, -45f, 45f) * d.tilt, k);
            root.SetPositionAndRotation(next, Quaternion.Euler(-pitch, yaw, -bank)); up = Vector3.up;
        }
    }
}

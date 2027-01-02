// The pilot that flies attract mode's demo (M3, piece 13; Edward, 2027-01-01: a "self-playing pilot" that aims,
// dodges and uses missiles, drones and bombs in the real game). It flies in strokes, one after another without a
// rest, to and fro across the enemy it is after, because a person is "constantly moving" (Edward, 2027-01-02).
// Each step it scores the eight headings and staying still, and turns toward the best, rounding the turn a little
// (Edward, 2027-01-02). Missiles need no order: they
// fire by themselves at what the radar locks, so aiming is what fires them. Plain functions, with no Phaser, page,
// clock or chance: the same state and view always give the same order.
import { eightWay, flightSpeed, moveShip, type Direction } from "./steering";

type Point = { x: number; y: number };

export type PilotView = {
  ship: Point;
  limits: { left: number; right: number; top: number; bottom: number };
  /** `solid` when touching its hull costs a hit. */
  enemies: readonly (Point & { halfWidth: number; solid: boolean })[];
  shots: readonly (Point & { vx: number; vy: number })[];
  chips: readonly Point[];
  bombs: number;
  /** The safe time after a hit or a lost ship. */
  safe: boolean;
};
export type PilotState = {
  /** The heading it has chosen, and how it is steering on the way round to it, which is never longer than 1. */
  heading: Direction;
  steer: Direction;
  /** Which stroke it is on, and how long it has been on it. */
  stroke: number;
  onStroke: number;
  /** The nearest it has been to the end of this stroke. */
  nearest: number;
  /** Where the enemy it is after was last seen. */
  target?: Point;
  sinceFormation: number;
  sinceBomb: number;
};
export type PilotOrder = { steer: Direction; cannon: boolean; formation: boolean; bomb: boolean };

/** How the pilot flies. Distances are in playfield pixels and times in seconds. */
export const pilotRules = {
  /** What comes within `reach` of the ship over the next `seconds`, looked at every `every`. */
  danger: { weight: 10, reach: 26, seconds: 0.6, every: 0.05 },
  /**
   * The strokes: to one side and then the other of the lowest enemy above the ship, by between `near` and `far`, and
   * up or down from `y` by as much as `rise`. With no enemy to be under they cross the middle, `idle` times as wide.
   * A stroke is over within `arrived` of its end, or once it has gone `past` after coming within `close` of it, or
   * after `most` seconds when something is in the way.
   */
  stroke: {
    weight: 2.5,
    near: 38,
    far: 76,
    y: 375,
    rise: 42,
    idle: 1.6,
    side: 14,
    arrived: 16,
    close: 48,
    past: 3,
    most: 1,
  },
  /**
   * It stays with the enemy it is after, which is the one within `near` of where that was, until another is lower by
   * `lower`: two at much the same height must not pull it to and fro.
   */
  target: { near: 30, lower: 24 },
  /** To the nearest chip below `from`, as a share of the way down the playfield's limits. */
  chip: { weight: 3, from: 1 / 3 },
  /** Seconds to turn right round, through a stop. The ship itself turns at once, as a player's does. */
  turnSeconds: 0.25,
  /** Against any heading but the last one, so the ship does not tremble. */
  steadiness: { weight: 1.5 },
  /** Against staying still, which is left for when every way out is worse. */
  rest: { weight: 2 },
  /** Strokes and chips are judged by where the ship would be this soon, and weighed for every `per` pixels. */
  goal: { seconds: 0.15, per: 40 },
  formationSeconds: 9,
  /** A bomb is for this many shots this close, and no sooner than `rest` after the last. */
  bomb: { shots: 3, reach: 130, rest: 15 },
};

const still: Direction = { x: 0, y: 0 };
const headings: readonly Direction[] = [
  still,
  ...Array.from({ length: 8 }, (_, i) => eightWay(Math.cos((i * Math.PI) / 4), Math.sin((i * Math.PI) / 4))),
];

export const newPilot = (): PilotState => ({
  heading: still,
  steer: still,
  stroke: 0,
  onStroke: 0,
  nearest: Infinity,
  sinceFormation: 0,
  sinceBomb: pilotRules.bomb.rest,
});

const sameHeading = (a: Direction, b: Direction) => a.x === b.x && a.y === b.y;
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);

/** Whether the heading pushes against a limit the ship is already at. */
const leaves = ({ x, y }: Direction, { ship, limits }: PilotView) =>
  (x < 0 && ship.x <= limits.left) ||
  (x > 0 && ship.x >= limits.right) ||
  (y < 0 && ship.y <= limits.top) ||
  (y > 0 && ship.y >= limits.bottom);

/**
 * The danger of a heading: how near every shot and hull comes at each moment ahead, added up. Adding rather than
 * taking the nearest makes it worth leaving something the ship is already close to.
 */
function dangerOf(heading: Direction, { ship, limits, shots, enemies }: PilotView) {
  const { reach, seconds, every } = pilotRules.danger;
  const closeness = (gap: number) => Math.max(0, 1 - Math.max(0, gap) / reach);
  let danger = 0;
  for (let i = 1; i <= Math.round(seconds / every); i++) {
    const time = i * every;
    const at = moveShip(ship, heading, time, limits) ?? ship;
    for (const { x, y, vx, vy } of shots) danger += closeness(Math.hypot(at.x - x - vx * time, at.y - y - vy * time));
    for (const hull of enemies) if (hull.solid) danger += closeness(distance(at, hull) - hull.halfWidth);
  }
  return danger;
}

/** Shares from 0 to 1 that never settle into a pattern, so that no two strokes in a row are alike. */
const varied = (stroke: number, step: number) => (stroke * step) % 1;
const goldenShare = 0.618034;
const silverShare = 0.414214;

/** Where stroke number `stroke` ends, about the enemy at `target` if there is one. */
function strokeEnd(stroke: number, target: Point | undefined, { limits }: PilotView): Point {
  const { near, far, y, rise, idle, side } = pilotRules.stroke;
  const reach = (near + (far - near) * varied(stroke, goldenShare)) * (target ? 1 : idle);
  const within = (x: number, margin: number) => Math.max(limits.left + margin, Math.min(limits.right - margin, x));
  // An enemy by the side is flown past on its inner side, so that there is room for a stroke both ways.
  const middle = within(target?.x ?? (limits.left + limits.right) / 2, side + near);
  return {
    x: within(middle + (stroke % 2 ? -reach : reach), side),
    y: y + rise * (2 * varied(stroke, silverShare) - 1),
  };
}

/** Whether the stroke is done, `left` from its end. */
function strokeOver(state: PilotState, left: number) {
  const { arrived, close, past, most } = pilotRules.stroke;
  state.nearest = Math.min(state.nearest, left);
  const gonePast = state.nearest <= close && left > state.nearest + past;
  return left <= arrived || gonePast || state.onStroke >= most;
}

/** What the pilot goes after in this view: the enemy to get under and the chip to fetch. */
function goalsIn({ ship, limits, enemies, chips }: PilotView, last: Point | undefined) {
  const above = enemies.filter(({ y }) => y < ship.y);
  const lowest = above.reduce<Point | undefined>((low, enemy) => (low && low.y >= enemy.y ? low : enemy), undefined);
  const { near, lower } = pilotRules.target;
  const kept = last && above.find((enemy) => distance(enemy, last) <= near);
  const target = kept && lowest && lowest.y - kept.y < lower ? kept : lowest;
  const chipsFrom = limits.top + (limits.bottom - limits.top) * pilotRules.chip.from;
  const chip = chips
    .filter(({ y }) => y >= chipsFrom)
    .reduce<Point | undefined>(
      (nearest, other) => (nearest && distance(ship, nearest) <= distance(ship, other) ? nearest : other),
      undefined,
    );
  return { target, chip };
}

/** How far a heading leaves the ship from what it is after, each distance by its weight. */
function farFromGoals(heading: Direction, view: PilotView, end: Point, chip: Point | undefined) {
  const { stroke, chip: chips, goal } = pilotRules;
  const at = moveShip(view.ship, heading, goal.seconds, view.limits) ?? view.ship;
  return (stroke.weight * distance(at, end) + (chip ? chips.weight * distance(at, chip) : 0)) / goal.per;
}

/** The best of the headings that stay within the limits. The first of equals, staying still before any. */
function bestHeading(state: PilotState, view: PilotView, end: Point, chip: Point | undefined) {
  let best = still;
  let least = Infinity;
  for (const heading of headings) {
    if (leaves(heading, view)) continue;
    const cost =
      (view.safe ? 0 : pilotRules.danger.weight * dangerOf(heading, view)) +
      farFromGoals(heading, view, end, chip) +
      (sameHeading(heading, state.heading) ? 0 : pilotRules.steadiness.weight) +
      (sameHeading(heading, still) ? pilotRules.rest.weight : 0);
    if (cost >= least) continue;
    best = heading;
    least = cost;
  }
  return best;
}

/** `way`, along one axis, unless there is only `room` enough to the limit it leads to for the ship to slow down in. */
function easedOff(way: number, steer: number, room: number, seconds: number) {
  const toStop = (flightSpeed * steer ** 2 * pilotRules.turnSeconds) / 4 + flightSpeed * seconds;
  return room <= toStop ? 0 : way;
}

/** `steer` after `seconds` of turning toward `heading`, easing off before a limit and never pushing against one. */
function easedSteer(steer: Direction, heading: Direction, view: PilotView, seconds: number): Direction {
  const { ship, limits } = view;
  const length = Math.hypot(heading.x, heading.y) || 1;
  const across = heading.x < 0 ? ship.x - limits.left : limits.right - ship.x;
  const along = heading.y < 0 ? ship.y - limits.top : limits.bottom - ship.y;
  const wanted = {
    x: easedOff(heading.x / length, steer.x, across, seconds),
    y: easedOff(heading.y / length, steer.y, along, seconds),
  };
  const away = distance(steer, wanted);
  // From one way to the opposite is a change of 2.
  const share = Math.min(1, (2 * seconds) / pilotRules.turnSeconds / (away || 1));
  const x = steer.x + (wanted.x - steer.x) * share;
  const y = steer.y + (wanted.y - steer.y) * share;
  return { x: leaves({ x, y: 0 }, view) ? 0 : x, y: leaves({ x: 0, y }, view) ? 0 : y };
}

/** What the pilot does for the next `seconds`. Moves `state` on. */
export function flyPilot(state: PilotState, view: PilotView, seconds: number): PilotOrder {
  const { target, chip } = goalsIn(view, state.target);
  state.target = target && { x: target.x, y: target.y };
  state.onStroke += seconds;
  let end = strokeEnd(state.stroke, target, view);
  if (strokeOver(state, distance(view.ship, end))) {
    state.onStroke = 0;
    state.nearest = Infinity;
    end = strokeEnd(++state.stroke, target, view);
  }
  state.heading = bestHeading(state, view, end, chip);
  state.steer = easedSteer(state.steer, state.heading, view, seconds);
  state.sinceFormation += seconds;
  const formation = state.sinceFormation >= pilotRules.formationSeconds;
  if (formation) state.sinceFormation = 0;
  state.sinceBomb += seconds;
  const { shots, reach, rest } = pilotRules.bomb;
  const close = view.shots.filter((shot) => distance(shot, view.ship) <= reach).length;
  const bomb = view.bombs > 0 && close >= shots && state.sinceBomb >= rest;
  if (bomb) state.sinceBomb = 0;
  return { steer: state.steer, cannon: view.enemies.length > 0, formation, bomb };
}

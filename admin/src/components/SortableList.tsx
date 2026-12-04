'use client';

import { useState, useTransition } from 'react';
import {
  DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent,
} from '@dnd-kit/core';
import {
  SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';

type Item = { id: string; node: React.ReactNode };

function Row({ item }: { item: Item }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: item.id });
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`card flex items-center gap-3 p-3 ${isDragging ? 'z-10 border-violet shadow-glow' : ''}`}
    >
      <button
        type="button"
        aria-label="Drag to reorder"
        className="cursor-grab touch-none select-none px-1 text-lg text-ink-muted active:cursor-grabbing"
        {...attributes}
        {...listeners}
      >
        ⠿
      </button>
      <div className="min-w-0 flex-1">{item.node}</div>
    </li>
  );
}

/** Drag-and-drop list. Saves the new order (array of ids) with ONE server action call when you drop.
 *  Only the ORDER (ids) is kept here; rows are always drawn from the latest `items`, so a row that changes (a new tag)
 *  shows at once. `onOrderChange` reports the order shown (after a drop, or back after a failed save). */
export function SortableList({
  items, onSave, onOrderChange,
}: {
  items: Item[];
  onSave: (ids: string[]) => Promise<{ ok?: boolean; error?: string }>;
  onOrderChange?: (ids: string[]) => void;
}) {
  const [order, setOrder] = useState(() => items.map((i) => i.id));
  const [msg, setMsg] = useState('');
  const [pending, start] = useTransition();
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  // keep in sync when the server sends a different list (after add / remove)
  const key = items.map((i) => i.id).join(',');
  const [lastKey, setLastKey] = useState(key);
  if (key !== lastKey) {
    setLastKey(key);
    setOrder(items.map((i) => i.id));
  }
  const byId = new Map(items.map((i) => [i.id, i]));
  const rows = order.map((id) => byId.get(id)).filter((i): i is Item => !!i);

  function onDragEnd(e: DragEndEvent) {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const before = order;
    const next = arrayMove(order, order.indexOf(String(active.id)), order.indexOf(String(over.id)));
    setOrder(next);
    onOrderChange?.(next);
    setMsg('Saving…');
    start(async () => {
      const res = await onSave(next);
      if (res.error) {
        setOrder(before);
        onOrderChange?.(before);
        setMsg(res.error);
      } else setMsg('Order saved ✓');
    });
  }

  return (
    <div>
      <p className="mb-2 h-4 text-xs text-ink-muted" aria-live="polite">{pending ? 'Saving…' : msg}</p>
      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
        <SortableContext items={order} strategy={verticalListSortingStrategy}>
          <ul className="space-y-2">
            {rows.map((i) => <Row key={i.id} item={i} />)}
          </ul>
        </SortableContext>
      </DndContext>
    </div>
  );
}

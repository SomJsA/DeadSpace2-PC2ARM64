package io.github.ds2port;

/** Left stick travel is radial. Only its outer band requests LB. */
final class MoveStick {
    static final int LB = 0x100;
    static final float TRAVEL = 1.2f;
    static final float ENTER = .82f, EXIT = .62f;
    private static final float DEAD = .10f;
    int x, y;
    boolean sprint;

    void clear() {
        x = y = 0;
        sprint = false;
    }

    void update(float dx, float dy) {
        float radius = (float) Math.hypot(dx,dy);
        float travel = radius / TRAVEL;
        if (!(travel > DEAD)) {
            clear();
            return;
        }
        sprint = travel >= (sprint ? EXIT : ENTER);
        // Compensate the PC game's inner dead zone. Preserve fine control
        // until the outer band, where the native game receives full travel.
        float speed = sprint ? 1f : .25f + .75f * (travel-DEAD)/(ENTER-DEAD);
        float scale = 32767f * speed / radius;
        x = Math.round(dx*scale);
        y = Math.round(dy*scale);
    }

    int buttons(int manual) {
        return sprint ? manual | LB : manual;
    }
}

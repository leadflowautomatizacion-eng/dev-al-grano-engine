import React from "react";
import { Composition, registerRoot } from "remotion";
import { TestShort } from "./TestShort";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="TestShort"
      component={TestShort}
      durationInFrames={150}
      fps={30}
      width={1080}
      height={1920}
    />
  );
};

registerRoot(RemotionRoot);

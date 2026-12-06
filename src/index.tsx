import React from "react";
import { Composition, registerRoot } from "remotion";
import { TestShort, TestShortProps } from "./TestShort";

const defaultProps: TestShortProps = {
  titulo: "TestShort",
  guion: "",
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="TestShort"
      component={TestShort}
      durationInFrames={150}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
    />
  );
};

registerRoot(RemotionRoot);
